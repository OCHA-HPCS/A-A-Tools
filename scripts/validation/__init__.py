"""Standalone validation pipeline for A&A Cell exposure model.

Collects historical TC events from GDACS, computes population exposure
using WorldPop 100m constrained rasters, fetches precipitation from
NASA GPM/IMERG, and compares against GDACS impact estimates.

Once validated, this approach migrates into scripts/initial_impact/.
"""
