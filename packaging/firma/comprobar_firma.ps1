# Comprueba que cada archivo tiene una firma Authenticode válida y con sello de tiempo.
# Lo usa .github/workflows/release.yml después de firmar; también sirve a mano:
#   pwsh packaging/firma/comprobar_firma.ps1 dist/control-gestos/control-gestos.exe dist/control-gestos-setup-2.0.0.exe
param([Parameter(Mandatory = $true, ValueFromRemainingArguments = $true)][string[]]$Archivos)

$fallos = 0
foreach ($archivo in $Archivos) {
    $firma = Get-AuthenticodeSignature -LiteralPath $archivo
    $firmante = if ($firma.SignerCertificate) { $firma.SignerCertificate.Subject } else { "(sin firma)" }
    $sello = if ($firma.TimeStamperCertificate) { "con sello de tiempo" } else { "SIN sello de tiempo" }
    Write-Host ("{0}: {1} · {2} · {3}" -f (Split-Path $archivo -Leaf), $firma.Status, $firmante, $sello)
    # Sin sello de tiempo, la firma deja de valer cuando caduca el certificado
    if ($firma.Status -ne "Valid" -or -not $firma.TimeStamperCertificate) { $fallos++ }
}
if ($fallos -gt 0) {
    Write-Error "$fallos archivo(s) sin una firma válida con sello de tiempo"
    exit 1
}
