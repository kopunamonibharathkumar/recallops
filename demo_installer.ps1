# demo_installer.ps1 - a fake "CloudSync" installer to practise getting stuck in.
# It installs nothing. Run:  powershell -ExecutionPolicy Bypass -File demo_installer.ps1
# The classic trap: "Next" stays greyed out until you tick "I accept the agreement".

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$form = New-Object Windows.Forms.Form
$form.Text = "CloudSync 3.2 Setup"
$form.Size = New-Object Drawing.Size(560, 420)
$form.StartPosition = "CenterScreen"
$form.FormBorderStyle = "FixedDialog"
$form.MaximizeBox = $false
$form.Font = New-Object Drawing.Font("Segoe UI", 9)

function New-Label($text, $x, $y, $w, $h, $size = 9, $bold = $false) {
    $l = New-Object Windows.Forms.Label
    $l.Text = $text; $l.Location = New-Object Drawing.Point($x, $y); $l.Size = New-Object Drawing.Size($w, $h)
    $style = if ($bold) { [Drawing.FontStyle]::Bold } else { [Drawing.FontStyle]::Regular }
    $l.Font = New-Object Drawing.Font("Segoe UI", $size, $style)
    return $l
}
function New-Button($text, $x) {
    $b = New-Object Windows.Forms.Button
    $b.Text = $text; $b.Location = New-Object Drawing.Point($x, 335); $b.Size = New-Object Drawing.Size(90, 30)
    $form.Controls.Add($b); return $b
}

$pages = @()
foreach ($i in 0..4) {
    $p = New-Object Windows.Forms.Panel
    $p.Location = New-Object Drawing.Point(0, 0); $p.Size = New-Object Drawing.Size(560, 325); $p.Visible = $false
    $form.Controls.Add($p); $pages += $p
}

# Page 0 - welcome
$pages[0].Controls.Add((New-Label "Welcome to the CloudSync 3.2 Setup Wizard" 30 30 480 30 14 $true))
$pages[0].Controls.Add((New-Label "This will install CloudSync on your computer. Click Next to continue, or Cancel to exit Setup." 30 80 480 50))

# Page 1 - license (the trap)
$pages[1].Controls.Add((New-Label "License Agreement" 30 20 480 28 13 $true))
$pages[1].Controls.Add((New-Label "Please read the following license agreement. You must accept it to continue." 30 50 480 22))
$lic = New-Object Windows.Forms.TextBox
$lic.Multiline = $true; $lic.ReadOnly = $true; $lic.ScrollBars = "Vertical"
$lic.Location = New-Object Drawing.Point(30, 78); $lic.Size = New-Object Drawing.Size(485, 170)
$lic.Text = "END USER LICENSE AGREEMENT`r`n`r`n1. You may install CloudSync on up to 3 computers.`r`n2. You may not redistribute the software.`r`n3. The software is provided as is, without warranty.`r`n4. CloudSync may check for updates automatically."
$lic.AccessibleName = "License text"
$pages[1].Controls.Add($lic)
$accept = New-Object Windows.Forms.CheckBox
$accept.Text = "I accept the agreement"; $accept.Location = New-Object Drawing.Point(30, 262); $accept.Size = New-Object Drawing.Size(250, 24)
$pages[1].Controls.Add($accept)

# Page 2 - options
$pages[2].Controls.Add((New-Label "Select Installation Options" 30 20 480 28 13 $true))
$pages[2].Controls.Add((New-Label "Install location:" 30 60 200 20))
$path = New-Object Windows.Forms.TextBox
$path.Location = New-Object Drawing.Point(30, 82); $path.Size = New-Object Drawing.Size(390, 24); $path.Text = "C:\Program Files\CloudSync"
$path.AccessibleName = "Install location"
$pages[2].Controls.Add($path)
$browse = New-Object Windows.Forms.Button
$browse.Text = "Browse..."; $browse.Location = New-Object Drawing.Point(428, 81); $browse.Size = New-Object Drawing.Size(88, 26)
$pages[2].Controls.Add($browse)
$shortcut = New-Object Windows.Forms.CheckBox
$shortcut.Text = "Create a desktop shortcut"; $shortcut.Location = New-Object Drawing.Point(30, 125); $shortcut.Size = New-Object Drawing.Size(300, 24); $shortcut.Checked = $true
$pages[2].Controls.Add($shortcut)

# Page 3 - ready
$pages[3].Controls.Add((New-Label "Ready to Install" 30 20 480 28 13 $true))
$pages[3].Controls.Add((New-Label "Setup is now ready to install CloudSync on your computer. Click Install to continue." 30 60 480 40))

# Page 4 - finished
$pages[4].Controls.Add((New-Label "Completing the CloudSync Setup Wizard" 30 30 480 30 14 $true))
$pages[4].Controls.Add((New-Label "CloudSync has been installed (demo only - nothing was really installed). Click Finish to exit." 30 80 480 50))

$back = New-Button "< Back" 240
$next = New-Button "Next >" 335
$cancel = New-Button "Cancel" 440

$script:page = 0
function Show-Page($n) {
    $script:page = $n
    for ($i = 0; $i -lt $pages.Count; $i++) { $pages[$i].Visible = ($i -eq $n) }
    $back.Enabled = ($n -gt 0 -and $n -lt 4)
    $next.Text = switch ($n) { 3 { "Install" } 4 { "Finish" } default { "Next >" } }
    $next.Enabled = if ($n -eq 1) { $accept.Checked } else { $true }
    $cancel.Visible = ($n -lt 4)
}
$accept.Add_CheckedChanged({ if ($script:page -eq 1) { $next.Enabled = $accept.Checked } })
$next.Add_Click({
    if ($script:page -eq 3) {
        $next.Enabled = $false; $form.Cursor = "WaitCursor"; Start-Sleep -Milliseconds 1500; $form.Cursor = "Default"
    }
    if ($script:page -eq 4) { $form.Close() } else { Show-Page ($script:page + 1) }
})
$back.Add_Click({ Show-Page ($script:page - 1) })
$cancel.Add_Click({ $form.Close() })

Show-Page 0
[void]$form.ShowDialog()
