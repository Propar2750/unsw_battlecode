
## Important things found and edge cases
### Turn Taking
The first player to move the turn is the one on the left(not sure), in moves it is alternate(in every independent game the same guy always make the first move)

Snakes take alternative turn afterwards the first snake moves(im guesing from the id you can get who is gonna move first), can be useful for attacking or pearl grabbing statergies


### Scoring Parameter
- Elimination
- Longest Dragon
- Greatest Total Length

Then Draw


### MAP:
Map contains 3 different things:
- Kelp: which is basically wall
- Portal: to teleport
- Pearls: Spawn Countdown

Also in maps it is allowed to wrap around the edges, you can also see through the borders

Map size can be queried as well

#### Symmetry
There can be symmetry: horizontal vertical 180 degree, cannot be requested from system (i say we dont need symmetry type as much, also it is difficult to analyze )

Way to analyze:
- Similar to cambc logic, using kelp, portral and pearls countdown logic

### Vision
- Cannot see through portal
- Vision wraps around the board

### Goal Deciding
We also have to decide for each snake that should i target enemy snake or a pearl target, both weightage can be calculated based on a new function which can be dependent on effective profit, gaining your size sometimes might be better than killing a small snake, or effective vice versa, also it can be deopendent on turn count and number of snakes alive


#### for pearl target
- every pearl target weightage can be calculated from a special function: as we know at which turn the pearl will spawn, we can calculate its reachability, that will we reach there before or after it being spawned, already spawned pearls can be said to have this variable true, another near it also a variable, for a pearl closer to another snake, you might wanna give them less prefrence, also closer pearls are more likely to us then farther pearls, also reachability from path planning should be considered 
- goal rechecking, waht if the pearl you were targetting gets eaten by someone, hard reset of goal, if the pearl is gonna spawn in future, and now a enemy gets near it, so we might think that enemy is thinking the same, it will eat it before you reach it, so better to recalculate goal before it
- Sometimes approaching target, path planning gives what should happen in ideal case, but if some safety condition gets executed then that means, we should either recalculate goal for our correct condition with preference of our past goal and new goal

#### for enemy target
- you should be able to calculae weightage based on enemy snkae length, sprintableO(basically its reachabilty, number of turn needed to kill it)
- we are mainly gonna use sprint attack, so here goal is kind of easy, but there should be a safety commision just before death, what if the snake you were targetting splitted or something, so effectiveky you have to recheck at every step is our past goal feasible
- recalculation of goal, what if the snake splitted so we should not prefer to attack it, new goal calculation needed at each turn
- Also sometimes you might not have enough energy for complete sprint attack, so what you can do is wait for sprint attack, using enemy snake direction try to predict and calculate movement in order to approach close to it, then sprint attack, sometimes like direction of enemy is going away from you, so it might be tough to reach it with normal movement + sprint, 
- in path planning, you can increase total possible sprint possible, by plannign your path to a existing pearl, to attack so we need to factor that in also,(like the enemy was approaching a pearl which is in front of it, then you eat that pearl and increase your sprint lenth to colide with that snake)

VERY IMPORTANT EDGE CASE:
A pearl which is very near to you gets very high weightage, and in the next there is a high chance that you can kill a snake close to you, which you didnt in last turn just to get that pearl, then it might be better to merge it, sprint attack plan through that pearl(to increase pssible sprint lenght) and then attack the enemy snake

IMPLEMENTATION OF PATH PLANNING WITH GOAL DECISION IS CRITICAL and also the most buggy area :(

### Movement
Basic path planning needed, for differnet modes different planning, 
- like for pearl reaching, after goal decision, we need to reach it, in the safest way, and other snake might block the movements, and as we cannot stop and wait here for the snake to move away, we actually need to go around it or kind of the sudden safety check succeds so we should either recalculate goal
- for enemy attack, we might use sprint attack which needs planning algo like A* everything is gonna be stationary when you gonna move

This is very important after every round the condition changes, so path plannign and goal planning need to be properly implemented when to prefer what

It is complusory to move in some direction, one way to skip moving this turn: do a minimum split of 2, which will skip movement for one turn

See here you can move anywhere but to move x steps you need, x-1 length to be given.(using sprint), 

also we can do a smart switch

Now, you can just put your head to tail, 
and bsically switch direction of movement, hence saving yourself

NOTE:
 One doubt, like sometimes the safety check might force us to do something we didnt wanted to do, for example forced to split due to some reason, then on what basis would be the next move decided, like our past goal was this, so should we remake our goal, or find if the previous goal is still satisfiable

It is always best to make a target pearl/ enemy head or whatever, but alwasy have the safety condition check before performing movement, if you cannot then there are multiple possibility what to do next after analyzing the conditions
- like there is one case: you were approachign for a pearl, but see that there is a friend snake that already got it, so now that pearl is gone, make yourself a new what to do goal, and decide movement according to it(like either you might target to attack your enemy, or approach a. new pearl, or explore) in each case, a new accordingly movement is decided
- another case you were targetting an enemy but it splitted or something, so attacking it might not be benefical, (you were targetting a snake of length 7 but now it became 2 + 5 length, and targeting length of two is not benefical)
so you change your movement before commiting wasted suicide
- if your enemy took your pearl, then one possibility might to kill it at that instant

### Splitting
There is one doubt i hav, which i think most probably resolves to this

The new snake whcih is formed after splitting, the snake at tail, is competely a new snake and does not have any prior map memories or target, meanwhike our original snake the snake at head most probably retains it memories

### portal
in portal generation it is writen, that it will follow the same orientation, so for a portal you can also mark safe direction and unsafe, for example there can be a portal which directly leads to a kelp prison, so you cna mark that portal direction as unsafe(in one direction only kepl prison), if both side kelp prison, then it is completely unsafe to enter the portal

Important:
Sometimes there is a chance that the kepl portal is of a little big size, so a snake of assume lenth 2 can enter and safely leave with lenth 6/7 from the prison(ex 3*3 prison with portal in between), so we have to mark each portal differently

Also it might be you enter a portal, and it is actually a prison of size n*n, sometimes it would be better to enter with size of 2 and then gain the size meanwhile camoing the portal so that any snake entering doesnt overcrowd it, having the prison to yourself might be really useful, as youb can enter with a length of 2 then leave with a large length

One thing observed in games, most of the strat with portal involves splitting instantenously

### pearls
now each pearl has a countdown timer, after the countdown reaches zero it will try to spawn pearl, it is successful only if the block is empty that tile, (pearl generation happens before any movement)


### Sonar
Use of sonar is kind of difficult, you can use when you see your teammate in vision, as far as i was able to get, it releases sonar at round n, and at round n+1 yourteammate recieves it, if it was not blocked by any enemy snake after being released

### Death
- Note: the movement is checked before the actual movement is done, like if your tail was going to move this turn, and your head was going to take its place, then it is not valid, it will kill itself, so circling yourself is not allowed, you need to have atleast 1 tile between head and tail
- invalid moves can kill you, so you can actually commit suicide if needed sometime, like an example, a portal leads you to a close space which will kill you if your whole body enters the portal(if your head enters then you are able to see whats inside), so you can do 2 things, split yourself and reduce your length to safe length if possible, and the other snake can safely exit, meanwhile 

### Analysis of other games
Currently most of the players have the smae statergy,
- try to not kill yourself or your own teammate (by head to head collision)
- as soon as you can split into 2, to increase the number of snake count, after some condition(either number of snakes or rounds), try to maximize length
- as soon as snakes enter portal, most of the snakes decides to split, 
-  SPRINT ATTACK: try to kill your opponent of length greater than you, using sprint power, simply collide head to head using sprint



## Current Strat Idea
#### First Read all the things above, most of the statergy is discussed there, here are some random strat things

- Basic safety, try to not hit yourself or your friend snake, try to avoid enemy of smaller lenght as they might attempt sprint attack on you, basic dodging mauever techniques discussed in movement section
- ranking enemy snakes as threat to us and have a defense mechanism for us
- pearl grabbing is an important thing, because of the countdown you can calculate each pearly you can get to, your friends or your enemies, discussed in pearl grabbing 
- Try to maximize number of snakes at the start, and the upper limit can be a function of grid size/ number of snakes
- larger length snakes can be used to kill oppponents without killing self - split into size of k when you see your enemy close to you, then the k size snake can sprint and kill enemy snake, here k can be a function of enemy closeness, (amount of ) 
- one important feature for snakes, any enemy snake you can see, can see you as well, that means there is a chance if you are a long snake the enemy snake might use sprint attack to kill you, so you can calculate danger of each snake, which will be a function of the snake size, and its closeness, a snake of size greater than you might not prefer to attack you
- self loop making to confuse enemies for some turn, then genocide

### defense
weight enemy snakes in the vision with danger level, it can be a function of their length and chances of them sprint attacking on you to kill you, the more the length the less chance for it to sprint onto you, its reachability to you also matter, it might not necessary be able to sprint attack you, so if there is very high chance of you as a large snake getting sprint attack its better to split/ manuever in order to save yourself.

You can  manuaver away from it, so that it cannot sprint attack you in one turn but here make sure you dont get into a new danger position which is close to another enemy snake, in splitting you simply make a new snake and teleprot to your head, so that tail might be safe and you survive that turn, but randomly splitting to reach your tail is very bad, because it might be possible there is a random enemy which can kill you next turn, so both possibilities need to weightaged and applied.

### pearl grabbing
dues to countdown of each block on its own, you can actually make a map of pearl generation, with which you can get at which turn any tile is going to have a pearl generated
 
so you can get potential tiles out of vision which might have pearls, there is a probability that the pearl is not generated if some snake was on it, or the pearl got consumed until you reached it, 

one important edge case, for example your friend snake and you both target the same pearl, then whoever has the first id will get it, and then head to head collision, so a good idea is to always have a check condition before moving onto a pearl (faced this bug in cambc real bad T_T) 


#### self loop 
read death first for reference

INITIAL LOOP GENERATION
- edge case: you are just behind your tail with allowed safe space(see death for further refrence), but a pearl is gonna spawn the next turn on that block, so there is this special closed loop you can form for 1 turn(the death condition will be falss, but as soon as you eat the pearly, your tail remains there,so the loop successfully is closed), but then the next turn we have to change movement direction

- a similar closed loop can be formed, but in that the direction of tail and direction head should be different(one should be NS, one EW), then closed loop can be made for 1 turn

KEEPING THAT LOOP ALIVE

See the loop is not allowed like the og snake game because the movement is checked before the actual movement, so if a loop is made, and then you try the old way, the tail moves simuntaneously with head, and head takes it place is not allowed

So either move in a different direction, or dont move at all, which we know we can do, by splitting, 

number of staying still allowed = number of splits allowed such that each child snake is able to split furter, so every time divide by 2, so number of turn = log(length),

this technique is effective if you can capture a large number of enemy snakes, after this either they themself die, or collide with one of snakes to make an opening, and if that opening is very large then there is problem, enemy snakes might leave

but if no opening is made, then you can commit genocide, all the 2 length directly kills all the enemy snakes, and a last friend snakes collects all the drooped pearls