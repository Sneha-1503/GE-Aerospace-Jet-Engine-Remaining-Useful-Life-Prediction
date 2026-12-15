# Open Fleet Health

Extract this ZIP and keep the two project folders beside Fleet Health.pbip. Open the .pbip in a current Windows copy of Power BI Desktop supporting Power BI Projects and enhanced PBIR. Select Refresh if the first load has no rows. The semantic model contains compressed source data for each table and needs no local path configuration. Select File → Save As if you need a PBIX copy.

Fleet Overview has the four fleet KPIs and a right-click engine drill-through. Degradation Analysis has subset and sensor selectors. Priority Maintenance Queue has a selectable threshold, a full-fleet toggle and per-engine histories. The default threshold is 30 flight cycles.

The project definition was validated against the Microsoft Power BI schemas. Desktop rendering, refresh, interaction and PBIX export were not verified in the build environment. The complete project also includes an independently tested browser preview.
