param([ValidateSet('inspect','convert','finalize')][string]$Mode = 'inspect', [string]$InputFile = '', [string]$OutputFile = '', [ValidateSet('Word','WPS')][string]$Application = 'Word')
$ErrorActionPreference = 'Stop'
$workspace = 'D:\Desktop\project'
$work = Join-Path $workspace 'report_work'
New-Item -ItemType Directory -Path $work -Force | Out-Null
Write-Output "Starting background $Application conversion"
$wordType = if ($Application -eq 'WPS') {[Type]::GetTypeFromProgID('KWPS.Application')} else {[Type]::GetTypeFromCLSID([Guid]'000209FF-0000-0000-C000-000000000046')}
$word = [Activator]::CreateInstance($wordType)
Write-Output 'Document application available'
$word.Visible = $false
$word.DisplayAlerts = 0
$word.AutomationSecurity = 3
try {
    if ($Mode -eq 'inspect' -or $Mode -eq 'convert') {
        $files = @('计算机工程实习报告模板.doc', '计算机工程实习报告-李文杰.doc')
        $results = @()
        foreach ($name in $files) {
            $path = Join-Path $workspace $name
            Write-Output "Reading $name"
            $doc = $word.Documents.Open($path, $false, $true, $false)
            Write-Output 'Document opened read-only'
            try {
                $paragraphs = @()
                for ($index = 1; $index -le $doc.Paragraphs.Count; $index++) {
                    $paragraph = $doc.Paragraphs.Item($index)
                    $paragraphs += @{index=$index; text=$paragraph.Range.Text; style=$paragraph.Range.Style.NameLocal; font=$paragraph.Range.Font.NameFarEast; size=$paragraph.Range.Font.Size; alignment=$paragraph.Format.Alignment; before=$paragraph.Format.SpaceBefore; after=$paragraph.Format.SpaceAfter; line_rule=$paragraph.Format.LineSpacingRule; line=$paragraph.Format.LineSpacing}
                }
                $tables = @()
                for ($index = 1; $index -le $doc.Tables.Count; $index++) {
                    $table = $doc.Tables.Item($index)
                    $tables += @{index=$index; text=$table.Range.Text; start=$table.Range.Start; end=$table.Range.End}
                }
                $sections = @()
                foreach ($section in $doc.Sections) {
                    $page = $section.PageSetup
                    $sections += @{width=$page.PageWidth; height=$page.PageHeight; top=$page.TopMargin; bottom=$page.BottomMargin; left=$page.LeftMargin; right=$page.RightMargin; header=$page.HeaderDistance; footer=$page.FooterDistance; start=$page.SectionStart}
                }
                $results += @{file=$name; pages=$doc.ComputeStatistics(2); text=$doc.Content.Text; paragraphs=$paragraphs; tables=$tables; sections=$sections}
                if ($Mode -eq 'convert') {
                    $docxName = if ($name -like '*模板*') {'template_reference.docx'} else {'old_report_reference.docx'}
                    $doc.SaveAs2((Join-Path $work $docxName), 16)
                    $doc.ExportAsFixedFormat((Join-Path $work ($docxName -replace '\.docx$','.pdf')), 17)
                }
            } finally {
                $doc.Close(0)
                [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($doc)
            }
        }
        $results | ConvertTo-Json -Depth 7 | Set-Content -LiteralPath (Join-Path $work 'reference_inventory.json') -Encoding utf8
        Write-Output 'Reference inspection completed; originals were opened read-only.'
    } else {
        $resolvedInput = (Resolve-Path -LiteralPath $InputFile).Path
        if (-not $resolvedInput.StartsWith($workspace + '\') -or $resolvedInput -notlike '*.docx') {throw 'Invalid report path'}
        $doc = $word.Documents.Open($resolvedInput, $false, $true, $false)
        try {
            $doc.Repaginate()
            $doc.ExportAsFixedFormat((Join-Path $work 'final_report.pdf'), 17)
            Write-Output ('Final page count: ' + $doc.ComputeStatistics(2))
            $doc.Close(0)
            [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($doc)
        } catch {
            $doc.Close(0)
            throw
        }
    }
} finally {
    $word.Quit()
    [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($word)
}
