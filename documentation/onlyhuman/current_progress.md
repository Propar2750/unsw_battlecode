# Current Progress

### NOTE: This is for our manual bot, which has all the codes in ourbot folder

## Mapping
Mapping implementation.md file ("git/docs/superpowers/specs/2026-09-21-map-storage-design.md"), read through it found that we can do two small changes, added them in issues
- Implemention of symmetry left in mapping, Symmetry is highly useful to us as it would make portal linking without exploration easy.
- In dynamic layer, we can always keep the state of our own body, difficult to track other snakes body, but easy to calculate it for self, also it is useful for path planning 

COMPLETED: Mapping.py in lib, is correctly implemented according to the documentation, one small change need to be done in it, it imports helper from my bot, better to add helper.py into lib 

- To look into how to deal with possible pearls , i am not sure about how these are being stored rn and these are definitely not being used. one small use case that is there is in find_pearls, where it targets a about to spawn pearl in its vision radius.
- Implemented self snake map storing
- implemented not getting trapped
- Shipped performance upgrades
- Greedily chases pearls. 
