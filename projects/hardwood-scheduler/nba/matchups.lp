% ============================================================
%  STAGE 1 · WHO PLAYS WHOM, AND WHERE  (82 games a team)
%  Input: team/1, conf/2, div/2 from league.py.
%  Output: hosts(H,A,N), "H hosts A N times", and cup(H,A).
% ============================================================

rival(A,B)  :- div(A,V), div(B,V), A != B.
sameconf(A,B) :- conf(A,C), conf(B,C), A != B, not rival(A,B).
otherconf(A,B) :- team(A), team(B), conf(A,C1), conf(B,C2), C1 != C2.

% Of the ten conference teams outside your division you play six four times and
% four three times: two "threes" from each of the other two divisions.
{ three(A,B) } :- sameconf(A,B), A < B.
three(B,A) :- three(A,B).
otherdiv(A,W) :- div(A,V), conf(A,C), div(X,W), conf(X,C), W != V.
:- otherdiv(A,W), #count{ B : three(A,B), div(B,W) } != 2.

% In two of your four three-game series you get the extra home game.
{ extra(A,B) } :- three(A,B), A < B.
extra(B,A) :- three(A,B), A < B, not extra(A,B).
:- team(A), #count{ B : extra(A,B) } != 2.

% How many times H hosts A.
hosts(H,A,2) :- rival(H,A).
hosts(H,A,2) :- sameconf(H,A), not three(H,A).
hosts(H,A,2) :- extra(H,A).
hosts(H,A,1) :- three(H,A), not extra(H,A).
hosts(H,A,1) :- otherconf(H,A).

% ---------- NBA Cup group stage ----------
% Each conference splits into three groups of five. Everyone plays the other four
% in their group once, two at home and two away. A Cup game is one of the regular
% meetings, so it counts toward the 82.
group(1..6).
cgroup(east,1..3). cgroup(west,4..6).
1 { in(T,G) : cgroup(C,G) } 1 :- team(T), conf(T,C).
:- group(G), #count{ T : in(T,G) } != 5.
% Spread each division across the groups.
:- group(G), div(_,V), #count{ T : in(T,G), div(T,V) } > 2.
gmate(A,B) :- in(A,G), in(B,G), A < B.
1 { cup(A,B) ; cup(B,A) } 1 :- gmate(A,B).
:- team(T), #count{ A : cup(T,A) } != 2.

#show hosts/3.
#show cup/2.
#show in/2.
