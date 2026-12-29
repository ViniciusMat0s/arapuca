$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$secretDir = Join-Path $repoRoot 'secrets'
if (Test-Path -LiteralPath $secretDir) {
    $existing = Get-ChildItem -LiteralPath $secretDir -Force
    if ($existing.Count -gt 0) {
        throw 'Local secrets directory is not empty; refusing to overwrite existing material.'
    }
} else {
    New-Item -ItemType Directory -Path $secretDir | Out-Null
}

$identity = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$acl = Get-Acl -LiteralPath $secretDir
$acl.SetAccessRuleProtection($true, $false)
$rule = [System.Security.AccessControl.FileSystemAccessRule]::new(
    $identity,
    [System.Security.AccessControl.FileSystemRights]::FullControl,
    [System.Security.AccessControl.InheritanceFlags]::ContainerInherit -bor
        [System.Security.AccessControl.InheritanceFlags]::ObjectInherit,
    [System.Security.AccessControl.PropagationFlags]::None,
    [System.Security.AccessControl.AccessControlType]::Allow
)
$acl.SetAccessRule($rule)
Set-Acl -LiteralPath $secretDir -AclObject $acl

try {
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    foreach ($name in @('db_password.txt', 'auth_encryption_key.txt')) {
        $bytes = New-Object byte[] 32
        $rng.GetBytes($bytes)
        $value = [Convert]::ToBase64String($bytes) + "`n"
        [System.IO.File]::WriteAllText(
            (Join-Path $secretDir $name),
            $value,
            [System.Text.UTF8Encoding]::new($false)
        )
        [Array]::Clear($bytes, 0, $bytes.Length)
        $value = $null
    }
} catch {
    Remove-Item -LiteralPath (Join-Path $secretDir 'db_password.txt') -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath (Join-Path $secretDir 'auth_encryption_key.txt') -Force -ErrorAction SilentlyContinue
    throw 'Secret bootstrap failed; partial files were removed.'
} finally {
    if ($null -ne $rng) {
        $rng.Dispose()
    }
}

Write-Output 'Created local Compose secrets; values were not displayed.'
