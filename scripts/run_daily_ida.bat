@echo off
:: ================================================================
:: Daily IDA Analysis — KoboToolbox to SharePoint
:: ================================================================
:: This batch file is designed to be called by Windows Task Scheduler.
:: It downloads the latest KoBo submissions, runs the IDA analysis,
:: and copies results to the SharePoint sync folder.
::
:: Setup:
::   1. Edit SHAREPOINT_DIR below to your OneDrive/SharePoint sync path
::   2. Edit PYTHON_EXE if your Python is in a different location
::   3. Run schedule_daily.bat to register the task, OR
::      register manually via Task Scheduler (see README section)
:: ================================================================

:: --- Configuration ---
set "PROJECT_DIR=%~dp0.."
set "PYTHON_EXE=python"
set "SHAREPOINT_DIR=C:\Users\Hussain\OneDrive - United Nations\TCMaila-SLB-NeedsAssessment"
:: Example SharePoint paths (uncomment and edit one):
:: set "SHAREPOINT_DIR=C:\Users\Hussain\NDMO - Documents\IDA Reports"
:: set "SHAREPOINT_DIR=C:\Users\Hussain\OneDrive - OCHA\SLB Maila\IDA Reports"

:: --- Run pipeline ---
cd /d "%PROJECT_DIR%"
echo [%date% %time%] Starting KoBo IDA pipeline... >> logs\kobo_pipeline.log 2>&1

if defined SHAREPOINT_DIR (
    %PYTHON_EXE% scripts/download_kobo.py --sharepoint "%SHAREPOINT_DIR%" >> logs\kobo_pipeline.log 2>&1
) else (
    %PYTHON_EXE% scripts/download_kobo.py >> logs\kobo_pipeline.log 2>&1
)

if %ERRORLEVEL% NEQ 0 (
    echo [%date% %time%] ERROR: pipeline failed with code %ERRORLEVEL% >> logs\kobo_pipeline.log
) else (
    echo [%date% %time%] Pipeline completed successfully >> logs\kobo_pipeline.log
)
