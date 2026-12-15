@echo off
rem Convenience wrapper: run the built Sculta CLI in this repository as `3d-agent`.
rem The internal binary name stays `sculta` so upstream merges stay clean.
setlocal
set "ROOT=%~dp0.."
if defined SCULTA_BIN (
  "%SCULTA_BIN%" %*
  exit /b %ERRORLEVEL%
)
if exist "%ROOT%\target\release\sculta.exe" (
  "%ROOT%\target\release\sculta.exe" %*
  exit /b %ERRORLEVEL%
)
if exist "%ROOT%\target\debug\sculta.exe" (
  "%ROOT%\target\debug\sculta.exe" %*
  exit /b %ERRORLEVEL%
)
where sculta >nul 2>nul
if %ERRORLEVEL%==0 (
  sculta %*
  exit /b %ERRORLEVEL%
)
echo 3d-agent: sculta binary not found. Build it with: cargo build --release 1>&2
exit /b 127
