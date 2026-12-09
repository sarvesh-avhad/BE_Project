# Run with Windows PowerShell. Only synthetic speech is written.
Add-Type -AssemblyName System.Speech
$local = Join-Path (Split-Path $PSScriptRoot -Parent) '.local'
New-Item -ItemType Directory -Force $local | Out-Null
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $voice.SetOutputToWaveFile((Join-Path $local 'test-speech.wav'))
    $voice.Rate = -2
    $voice.Speak('A database stores information in tables. A primary key identifies one row in a table. A foreign key links one table to another. For example, each student has a unique student number.')
} finally { $voice.Dispose() }
