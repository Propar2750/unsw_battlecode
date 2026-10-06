P1 - (E-POL and F-POL )
    P2 - #50 (to adress later) js make sure that queen does not go into pocket or fog, if its room check fails
    than it doesnt consider it.
    P3 - Add R-Pol
    P4 - seems fine
    P5 - E-Pol,F-Pol,R-Pol
    P6- fine
    P7 - A* should not be too costly this case shdnt exist
    chase path should have BFS
    Chase - E0F0R0

  also make this change that queen also outputs r0r1andr2 . and doesnt forcefully put 1-->2 masking
  S1,S2- shouldnt room be r2 .
  S3- yeah this normal queen pol it is fine.
  S4 - E0 F0 R0 
  S5 - is all right 
  S6 - all right 
  S7 - E1 F1 R1 
  S8 - all right 
  S9 - all right 
  S10 - all right but make sure that the queen never goes into fog 
  N1 - all right 
  N2 - all right , threat detection uses E2 and movement uses F0 and R0 
  N3 - all right E3 is for evaluating is the trade is worth it . 
  N4 - add F1 
  N5 - all right 
  N6 - all right 
  N7 - all right 
  N8 - all right 
  N9 - all right 
  N10 - all right 
  N11 - all right 
    

