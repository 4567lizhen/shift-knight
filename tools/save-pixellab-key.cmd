@echo off
rem Copy the Secret on pixellab.ai/account first, then double-click this file.
powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0save-key.ps1" -Name PIXELLAB_API_KEY -Prefix pixl_ %*
