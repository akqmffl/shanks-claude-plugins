param([Parameter(Mandatory=$true)][string]$Deck,[Parameter(Mandatory=$true)][string]$Output)
$ErrorActionPreference='Stop'
$deckPath=(Resolve-Path -LiteralPath $Deck).Path
$outputPath=[IO.Path]::GetFullPath($Output)
if($outputPath -eq [IO.Path]::GetDirectoryName($deckPath)){throw 'Use a dedicated Office verification subdirectory'}
[void](New-Item -ItemType Directory -Path $outputPath -Force)
$receipt=@{status='running';pid=$PID;started=(Get-Date).ToString('o');input_hash=(Get-FileHash -LiteralPath $deckPath -Algorithm SHA256).Hash.ToLower();input=$deckPath;checks=@{};rendered=@()}
$statusPath=Join-Path $outputPath 'office-verification.json'
$receipt.validator_version='1.1.1';$receipt.script_hash=(Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLower()
$receipt | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $statusPath -Encoding utf8
$before=@(Get-Process POWERPNT -ErrorAction SilentlyContinue)
$app=$null;$presentation=$null;$copy=$null
try {
 $app=New-Object -ComObject PowerPoint.Application
 Write-Output 'Opening native presentation'
 $presentation=$app.Presentations.Open($deckPath,-1,0,0)
 $receipt.office_version=$app.Version;$receipt.slide_count=$presentation.Slides.Count
 $slideWidth=[double]$presentation.PageSetup.SlideWidth;$slideHeight=[double]$presentation.PageSetup.SlideHeight
 $receipt.canvas=@{width=$slideWidth;height=$slideHeight};$receipt.geometry=@();$geometryIssues=@()
 function Check-Shapes($shapes,$pageNumber){
  foreach($shape in $shapes){
   if($shape.Type -eq 6){Check-Shapes $shape.GroupItems $pageNumber;continue}
   $semantic=($shape.HasTable -eq -1 -or $shape.HasChart -eq -1 -or ($shape.HasTextFrame -eq -1 -and $shape.TextFrame.HasText -eq -1))
   if(-not $semantic){continue}
   $row=@{slide=$pageNumber;name=$shape.Name;left=[double]$shape.Left;top=[double]$shape.Top;width=[double]$shape.Width;height=[double]$shape.Height}
   if($shape.HasTable -eq -1){$actualHeight=0.0;foreach($tableRow in $shape.Table.Rows){$actualHeight+=[double]$tableRow.Height};$row.table_rows_height=$actualHeight;if($actualHeight -gt $row.height+2){$row.height=$actualHeight}}
   if($shape.HasTextFrame -eq -1 -and $shape.TextFrame.HasText -eq -1){
    $range=$shape.TextFrame2.TextRange;$row.text_bound_height=[double]$range.BoundHeight;$row.text_bound_width=[double]$range.BoundWidth
    if($row.text_bound_height -gt $row.height+3 -and [Math]::Abs([double]$shape.Rotation % 180) -lt .1){$script:geometryIssues+=@{slide=$pageNumber;shape=$shape.Name;issue='text exceeds its editable frame';actual=$row.text_bound_height;available=$row.height}}
    if($row.text_bound_width -gt $row.width+3 -and [Math]::Abs([double]$shape.Rotation % 180) -lt .1){$script:geometryIssues+=@{slide=$pageNumber;shape=$shape.Name;issue='text exceeds its editable frame width';actual=$row.text_bound_width;available=$row.width}}
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($range)
   }
   if($row.left -lt -1 -or $row.top -lt -1 -or $row.left+$row.width -gt $slideWidth+1 -or $row.top+$row.height -gt $slideHeight+1){$script:geometryIssues+=@{slide=$pageNumber;shape=$shape.Name;issue='semantic object outside slide';bounds=$row}}
   $script:receipt.geometry+=,$row
  }
 }
 foreach($page in $presentation.Slides){Check-Shapes $page.Shapes $page.SlideIndex}
 $receipt.geometry_issues=$geometryIssues
 $render=Join-Path $outputPath 'rendered';[void](New-Item -ItemType Directory -Path $render -Force)
 $renderWidth=[int][Math]::Round(900*$slideWidth/$slideHeight)
 $receipt.rendered=@();$receipt.rendered_pages=@()
 foreach($page in $presentation.Slides){$file=Join-Path $render ('slide-{0:D4}.png' -f [int]$page.SlideIndex);$page.Export($file,'PNG',$renderWidth,900);$receipt.rendered+=,$file;$receipt.rendered_pages+=@{slide=[int]$page.SlideIndex;path=$file;sha256=(Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLower()}}
 if($receipt.rendered.Count -ne $receipt.slide_count){throw 'Slide render count does not match presentation'}
 Write-Output 'Rendered original presentation'

 if($geometryIssues.Count -gt 0){throw ('Office geometry check failed: '+($geometryIssues | ConvertTo-Json -Depth 6 -Compress))}
 $probe=Join-Path $outputPath 'editable-probe.pptx';$presentation.SaveCopyAs($probe,24)
 $presentation.Close();[void][Runtime.InteropServices.Marshal]::ReleaseComObject($presentation);$presentation=$null
 $copy=$app.Presentations.Open($probe,0,0,0)
 $tests=@();$changedText=$false;$changedTable=$false;$changedChart=$false;$movedShape=$false
 $inventory=@{text=0;table=0;chart=0;position=0}
 function Edit-Shapes($shapes,$slideNumber,$parents){
  foreach($shape in $shapes){
   $shapePath=@($parents)+@([string]$shape.Name)
   if($shape.Type -eq 6){Edit-Shapes $shape.GroupItems $slideNumber $shapePath;continue}
   if($shape.HasTextFrame -eq -1 -and $shape.TextFrame.HasText -eq -1){
    $script:inventory.text++
    if(-not $script:changedText){$shape.TextFrame.TextRange.Text='편집 검증 / EDIT VERIFIED';$script:tests+=@{slide=$slideNumber;shape=$shape.Name;path=$shapePath;type='text';expected='편집 검증 / EDIT VERIFIED'};$script:changedText=$true}
   }
   if($shape.HasTable -eq -1){
    $script:inventory.table++
    if(-not $script:changedTable){$shape.Table.Cell(1,1).Shape.TextFrame.TextRange.Text='표 셀 수정';$shape.Table.Columns.Item(1).Width+=4;$script:tests+=@{slide=$slideNumber;shape=$shape.Name;path=$shapePath;type='table';expected='표 셀 수정';width=[double]$shape.Table.Columns.Item(1).Width};$script:changedTable=$true}
   }
   if($shape.HasChart -eq -1){
    $script:inventory.chart++
    if(-not $script:changedChart){
     Write-Output 'Editing native chart series'
     $chart=$shape.Chart;$series=$chart.SeriesCollection(1);$seriesValues=@($series.Values);$seriesValues[0]=987.0;$series.Values=$seriesValues
     $chart.Refresh();$script:tests+=@{slide=$slideNumber;shape=$shape.Name;path=$shapePath;type='chart';expected=987.0};$script:changedChart=$true
     [void][Runtime.InteropServices.Marshal]::ReleaseComObject($series);[void][Runtime.InteropServices.Marshal]::ReleaseComObject($chart)
    }
   }
   if($shape.Name -match '\.node|diagram\.'){
    $script:inventory.position++
    if(-not $script:movedShape){$shape.Left+=7;$script:tests+=@{slide=$slideNumber;shape=$shape.Name;path=$shapePath;type='position';expected=[double]$shape.Left};$script:movedShape=$true}
   }
  }
 }
 foreach($slide in $copy.Slides){Edit-Shapes $slide.Shapes ([int]$slide.SlideIndex) @()}
 $receipt.inventory=$inventory
 $performed=@{text=$changedText;table=$changedTable;chart=$changedChart;position=$movedShape}
 foreach($kind in $inventory.Keys){if($inventory[$kind] -gt 0 -and -not $performed[$kind]){throw ('Native edit test missing: '+$kind)}}
 if($tests.Count -eq 0){throw 'No editable semantic objects were tested'}
 $copy.Save();$copy.Close();[void][Runtime.InteropServices.Marshal]::ReleaseComObject($copy);$copy=$null
 Write-Output 'Saved edited copy; reopening'
 $copy=$app.Presentations.Open($probe,-1,0,0)
 foreach($test in $tests){
  $shape=$null;$collection=$copy.Slides.Item($test.slide).Shapes
  for($i=0;$i -lt $test.path.Count;$i++){$shape=$collection.Item([string]$test.path[$i]);if($i -lt $test.path.Count-1){$collection=$shape.GroupItems}}
  switch($test.type){
   'text' {if($shape.TextFrame.TextRange.Text -ne $test.expected){throw 'Text edit did not persist'}}
   'table' {if($shape.Table.Cell(1,1).Shape.TextFrame.TextRange.Text -ne $test.expected){throw 'Table edit did not persist'};if([Math]::Abs([double]$shape.Table.Columns.Item(1).Width-$test.width) -gt .1){throw 'Table column width edit did not persist'}}
   'chart' { $values=@($shape.Chart.SeriesCollection(1).Values);if([double]$values[0] -ne 987.0){throw 'Chart data edit did not persist'} }
   'position' {if([Math]::Abs([double]$shape.Left-$test.expected) -gt .1){throw 'Shape position did not persist'}}
  }
 }
 $probeRender=Join-Path $outputPath 'edited-rendered';[void](New-Item -ItemType Directory -Path $probeRender -Force);$receipt.edited_rendered=@()
 foreach($number in @($tests.slide | Sort-Object -Unique)){$file=Join-Path $probeRender ('slide-{0:D4}.png' -f [int]$number);$copy.Slides.Item([int]$number).Export($file,'PNG',$renderWidth,900);$receipt.edited_rendered+=,$file}
 $receipt.checks=@{text=$changedText;table=$changedTable;chart=$changedChart;diagram_move=$movedShape;edit_reopen=$true;geometry=$true}
 $receipt.tests=$tests;$receipt.status='passed';$receipt.exit_code=0
} catch {$receipt.status='failed';$receipt.error=$_.Exception.ToString();$receipt.exit_code=1}
finally {
 foreach($doc in @($copy,$presentation)){if($doc){try{$doc.Close()}catch{};[void][Runtime.InteropServices.Marshal]::ReleaseComObject($doc)}}
 if($app){if($before.Count -eq 0 -and $app.Presentations.Count -eq 0){$app.Quit()};[void][Runtime.InteropServices.Marshal]::ReleaseComObject($app)}
 $receipt.finished=(Get-Date).ToString('o');$receipt | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $statusPath -Encoding utf8
}
if($receipt.status -ne 'passed'){throw $receipt.error}
Write-Output ($receipt | ConvertTo-Json -Depth 8 -Compress)
