@echo off
rem Runs a program for the command line or a batch file in this window, see winegui/launchers.py.
rem !NAME! instead of %NAME%, because cmd would read special characters in the latter as its own.
setlocal enabledelayedexpansion
title !WINEGUI_NAME!
if defined WINEGUI_BATCH goto batch
"!WINEGUI_PROGRAM!" !WINEGUI_ARGUMENTS!
rem a status of Windows: it broke down, or could not start at all, which Wine GUI explains
if %errorlevel% lss 0 exit %errorlevel%
if not defined WINEGUI_HINT exit
echo.
echo !WINEGUI_HINT!
cmd /c exit 0
echo on
@goto :eof

:batch
rem in a cmd of its own, where an exclamation mark is nothing special
cmd /v:off /s /c ""!WINEGUI_PROGRAM!" !WINEGUI_ARGUMENTS!"
exit %errorlevel%
