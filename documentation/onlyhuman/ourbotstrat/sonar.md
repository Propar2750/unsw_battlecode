# SONAR

## Properties
- In the new sonar version, now signal can be sent N,E,S,W, with an unsigned 64 bit integer
- In one turn it can send sonar in all four directions
- If the dragon is alive after completing its turn, then we send the sonar
- It wraps around board, also passes through portal
- stops at kelp or a dragon, can reach own self
- max dist = H + W
- TIR: the sonar sent towards our body direction, the 4th edge to where our body is in, respective to tail, will exit from the tail, pointing in tails direction
- Sending two sonar in same direction: only results in sending of one sonar
- A sonar send by the dragon, will say travel completely for that turn, then wherever it hit, it will be read by that dragon on his turn(this dragon turn will come after the orginal dragon turn, so in either the same round, or in next round)
- Echoes: we can get what our sonar hits in the next turn, but we get the total count of each differnt thing we hit, like if we send two sonars, and we get 1 hit ally, 1 hit, enemy, then we cannot get which hit which?, for 4 sonar we get how many hit kelp, ally head, ally body, enemy head, enemy body


## How can we use it
NOTE: We would be required to encode it is such that our enemy cant missuse it

NOTE: (not much ueful) If any sent sonar returns to you, that would mean two things, nothing collided it in the path, now two ways also, either it travelled a completely straight path back to your body(you can validate it, you have your body state always in dyanamic map, then M+N < the distance between head and the last dragon part of self), or there existed a portal through which the sonar bypassed, (this means the line of recieving also changes, not necessary the sonar will be recieved in the same line as head, it might be recieved in a shifted line)

### Use 0: Sharing static map info in random directions
Each turn, each snake can keep sending sonar out with your own static map info

Benefit, assume someone has seen 1 link of the portal, and another snake has seen the other, sharing this static map info would help us simply know the portal connection, someone might have complete portal info, someone might have none, so static map sharing would make life easier

Cost, It might be costly to encode and decode, but it should not have a major effect as you will only send at most 4 sonar each turn, and would have to decode a limited number only

### Use 1: Passing memory to child
If snake decide to split, then its child dont get its memory/map (im thinking of making a variable memory to store the state of our snake, which will include what it was doing, what it is able to see etc)

So fix, if the snake ever decides to split, then it sends a sonar towards its body after splitting, the sonar will definately reach the child(due to TIR property), and hence would gets it memory, we will at minimum pass the map info

Note: we can only trust the static part of the map, the dynamic part even if passed through sonar is not trustable as there can by any number of k turns that can happen before the dragon actually recieves sonar

Issue(Parv): we cant share the entire static map info as that would require way more than 64 bits, we can share what was its role , what are immediate thretas, portal info etc. 

Benefit, we just want the initial snakes to nicely explore the map, all the child snakes will then have a definate map, which will be pretty good for goal calculations

Basically this means both the snakes now share same memory, they can know what we were trying to do

### Use 2: Passing portal safety info and then pass it further around
Currently portal exploration is very risky, because it might result into a trap, and one snake might have entered it has no way of conveying it out

So what we can do, a snake of length 4 (or a larger snakes break into a snake of lenght 4 + x') can enter the portal, lets assume there is enough space for it to just enter the portal, after entering the portal, the snake immediately splits into two and sonars all the info to its child now even if the snakes dies inside the portal, the child which is jut spawned has all the info, 

Here the concept of memory state passing through sonar can be extremely helpful, we also encode in the sonar, that the parent had entered this portal, now the child should prioritize passing the info of this portal connection to atleast k snakes (either using sonar, or gaining length and then splitng to pass info to future generation).(here k can be calculated using special use of echoes, each sonar returns how many allies got out info, so we can keep a base condition that atleast some k' snake should recieve the info, before the special child can turn normal)

So this special child would have a special goal, dont die (we already try to avoid accidental death, the other reason might be  attempting a sprint attack, so we dont want that (only do sprint attack if you are getting very high value, or you have enough length to split and pass the info to child then sprint attack to kill, and also make that grandchild the special child, with same logic))

This logic of passing memory state, that why did the parent formed you can be really helpful in different cases, like here, entering the portal the parent passed the portal info to the special child who would iterate it furter (by USE 0), and hence every snake would slowly knows how each portal connects eventually. Passing memory can be also thought as of commanding the newly generated snake what it needs to do, for example a snake of length 13 can break into lenght of 4 and 9 and tell the 4 length snake to check the portal by itself, so that length of 13 is not risked as well as portal is successfully explored

Now, one thing in this, we assumed that the snake that entered the portal was able to survive and didnt die immmediately, (head didnt collided with another snake), what if it died, that means there was already some other snake present inside, we can make a new use of sonar using this.

### Use 3: Checking what lies ahead where you cant see 
For some turn we can do, lets skip on USE:0, then in one particular direction release a sonar, when you get back the echo, you can know what lies in that direction, but this can not be trusted, as there might be portal present which transfered the sonar to somewhere else, hence we should kind of like skip this for now
(Parv) I think we should ignore this use case but not because of portals since that is a very less likely eent, even in normal case we cant know how far ahead something is there, so like knowing if an enemy snake is ahead of a kelp is ahead is not really useful information

### Use 4: Complicated defence mechanism
This is based on the ability of a snake to make a child of length k, and then command it what should it do

Now lets say a snake get of a large length (say for like 30 lenght (inn reality this number should be a function of map size and other parameters)), now this snake is at a very high risk of either dying or breaking into smaller length in order to survive, so what a thing this snake can do

As we know head can follow tail, but it needs a minimum distance of 1 in between, now what this snake does is make a small snake of size 3/4 separate it out and then the large snake starts following its new tail, such that a loop is formed, now the problem here the head of the large snake is vulnerable to enemies, so what the 3/4 length snake does?

It is ordered by the larger snake to cover its head for each case, basically move just next to the larger snake head, so that not enemy snake can target it

This things sounds really helpful, but would be a pain to implement, because there are a lot of condition to take into factor, the smaller snake and the larger snake will be constant communication using sonar, now the larger snake should be always able to follow its tail, lets assume it is able to make a successful loop, then the smaller snake needs to move around the boundary of the larger snake loop

See a case where another snake might be on the boundary of the large snake loop, so the small snake should move out of the path and be free, such that the large snake gets place to move away and save itself

FOR NOW, skip this USE 4, as it is very complicated and does not feel feasible, as there are a lot of complexities and edge cases to be taken care of, so we should not even consider this as a use case for sonar.

(Parv) I like this usecase , it seems tough but so far seems like the most useful use of sonar just communicating portal info would lead to slightly more info but it isnt exactly a game changing thing, like very minor improvement from normal even if you know the portals location.

### Use 5 : Co-ordinated attack on long snakes. 
- Can consider it but idts it is much useful becuase the lack of accurately estimating opponents length and the fact that you can already sprint to kill. 
- How it would work is like if there are 2 friendly snakes and a a long enemy snake they will communicate for one to attack its head and one to head towards its tail. and then if sprint is possible that would result in a kill obviously o that otherwise close is in on the head and if the snake tries to escape through splitting our other snake is there and is tracking the snake id he notices the snake id somehowsuddenly changed in the map) , ig mapping should also work on detecting splitting of opponent nd friendlies if possible. and if it detects that it can assume that it needs to attack now. (and that it is a long snake, because it earlier knew that it was a long snake.)

### Use 6 : Accurately estimating opponents snakes length 
- This is very tough but yeah we should think about it

## Conclusion
The best usecase i feel for this sonar is the use 0, use 1, use 2, they are not at all complicated and exponentially increases our utility, the biggest ability that a new snake generated will start at the same memeory level is very helpful
(Parv) : Cant have the full same memory 

As well as the ability to command what the new snake should do, we can think about more usecsaes for this other than the portal exploration i mentioned, portal exploration is really strong ability, defence mechanism though very complicated can be really helpful for large open maps (we should think of more such use cases but which are easier to implement)

The point here to highlight is, any snake can make a new child, and command it what to do, thinking about more uses like this can make us unique

We should think of more cases where commanding the child what to do might be useful, as now both snakes which are genreated are at same memory level, hence any snake can be asked to do any task
