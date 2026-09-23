# Current Progress

### NOTE: This is for our manual bot, which has all the codes in lib folder

## Mapping
Mapping implementation.md file ("git/docs/superpowers/specs/2026-09-21-map-storage-design.md"), read through it found that we can do two small changes, added them in issues
- Change the spawn variable in static layer to store countdown, this will be able to give us next_pearl for any tile easily, no need to have next_spwan in dynamic layer then
- In dynamic layer, we can always keep the state of our own body, difficult to track other snakes body, but easy to calculate it for self, also it is useful for path planning 

COMPLETED: Mapping.py in lib, is correctly implemented according to the documentation, one small change need to be done in it, it imports helper from my bot, better to add helper.py into lib 