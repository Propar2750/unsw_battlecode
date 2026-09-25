# Problems and Imporvements for gpt bot

## Problems
- Currently our gpt bot, does not travel into unknown portals at all, 
- The snake should try not to occupy spaces on which pearl is gonna spawn, like if we reach before the pearl is spawned, dont occupy the space which you targeted, because if you stand on it then the pearl will be wasted

## Improvements
- It can take inspiration from claude bot, as it is pretty good in random exploration for some reason
- Its a simple check condition i suppose, rather than standing on the pearl spawning tile, plan your route such that you reach the pearl at the perfect moment, this ensures two thing reaching before time, and risky looping around the pearl can be avoided, we can plan our body state, such that the snake gets least restricted by himself 

## Gpt Bot vs Claude bot
- Our current gptbot outperforms claudebot9 due to shear effect of sprint attack, attack strat in gpt bot, but without that sprint bot, the claude bot outperform gptbot, we can use claudebot9 as a baseline comparison for mapping, movement, pearl collection, death avoidation, and most importantly maintaing a long snake length(that is not entrapping it by itself), Claudebot9 excels at this and on large empty maps is able to keep upto 70 size snakes alive

- Gpt bot was allowed to take inspiration completely from claude bot, but is still not able to perform like claude bot with sprint attack off, not able to understand why, is it the iterations in claude bot that was able to tune things so good, that it became perfect in movements and survival considering completely passive environment (that is no one attacks no one)