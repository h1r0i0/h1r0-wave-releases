# WAVE-006-W / WAVE-004-COVER · Motion 02
Windows Platform → Supervisor, agent/windows-platform-motion02 → development, base a74f5e6a543f1e309830eb77ac3252d28c6402f9. Owns Player, Renderer panel dispatch and device panel visibility. No changes to native style, frame constants or splash.

Linux isolated Player methods (AST, substituted native calls). Initial five failures then five passes. Closing history also routed hits to settings at es=.95. With panel checks seven passed in 0.007s before strengthening OBS to require real PNG in Windows CI. Run python -m unittest discover -s tests -p test_window_motion.py -v.

* Hide during seek, volume, move or scale drag can lose release and lock expansion. Cancel capture state, provisional values and button feedback. Restore from tray and settings on the frame interval instead of waiting for a background 250 ms tick. Test native minimize and return with one action. Closing must win over a simultaneous hide request.
* Preserve history through fade instead of drawing settings rows. Reject settings clicks while leaving. Retest close at es=.95 and rapidly reopen both panels.
* Delayed image after an empty OBS publication at the same version previously never scaled. Invalidate cache on decode. Expect blank, PNG, then no redundant bytes.

Next test real Windows taskbar, tray, drag interruption, OBS and panel transitions on mixed DPI. No frame-time or physical acceptance. Both streaks 0/10.

## WAVE-006-CLIP · P1 · follow-up to 59843a1

Linux Qt 5.15.15 compatibility raster with the #15 fixture, light/dark. At 50% portrait and 75% square, end time, progress and buttons exceeded card width and spectrum crossed the volume row. Use instantaneous width for paint, hit, drag and seek. Adjust spectrum path and volume reveal, keeping fully open and closed geometry. Supervisor found residual square peak y=213.44 at 90%. Strengthened regression failed, then passed after limiting peak height to keep y>=225 during reveal. Three layout tests PASS, 6006 sampled spectrum states had positive bar heights. Player methods isolated with Qt 5 image encoding 7/7 PASS. Renderer raster tests 2/2 PASS. Of 36 PNG pairs only intermediate square and portrait stages differed. Physical retest still required, including multiple sources, high audio levels, reversal, mixed DPI and reduced motion.
