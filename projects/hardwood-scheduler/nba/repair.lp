% ============================================================
%  REPAIR · re-date one stretch of a complete season
%  repair.py runs this over and over (large-neighborhood search). The whole
%  season is always complete: the games on nights first..last are freed,
%  everything else stays put, and clingo re-dates the freed games to break
%  as few bylaws as possible. The season only ever gets better, and it is
%  finished when nothing is broken anywhere.
%
%  Hard here: one game a night, the number of meetings, Cup games stay on
%  their Cup nights, and the traditional slates. Everything else is counted
%  and minimized, the house rule first.
%
%  Input: the league facts, plus
%    fixed(H,A,D)  a game that stays where it is (outside the stretch, or a Cup game)
%    free(H,A,N)   H hosts A N times somewhere in the stretch
%    cur(H,A,D)    where the freed games are now (a hint, not a rule)
% ============================================================
#const first = 1.
#const last = days.
#defined fixed/3. #defined free/3. #defined cur/3.

playable(D) :- day(D), not dark(D), not cup_ko(D).
% Freed games can go on any playable night in the stretch except a Cup night
% or a night whose slate is set by tradition.
special(1). special(days). special(D) :- christmas(D). special(D) :- mlk(D).
slot(D) :- playable(D), D >= first, D <= last, not cup_night(D), not special(D).
% Stretches of K+1 nights starting on D that overlap the freed nights.
check(D,K) :- day(D), K = 0..15, D <= last, D+K >= first, D+K <= days.

N { on(H,A,D) : slot(D) } N :- free(H,A,N).
on(H,A,D) :- fixed(H,A,D).

home(H,D) :- on(H,_,D).
away(A,D) :- on(_,A,D).
plays(T,D) :- home(T,D).
plays(T,D) :- away(T,D).

% Hard: one game a night.
:- team(T), slot(D), 2 #count{ h,A : on(T,A,D) ; a,H : on(H,T,D) }.

% Counted and minimized (weight 3 for the house rule, 1 for the rest):
% 2. The house rule: back-to-backs only at home.
bad(3,b2b,T,D) :- check(D,1), team(T), plays(T,D), plays(T,D+1), away(T,D).
bad(3,b2b,T,D) :- check(D,1), team(T), plays(T,D), plays(T,D+1), away(T,D+1).
% 3. No three in three, no four in five.
bad(1,t3,T,D) :- check(D,2), team(T), plays(T,D), plays(T,D+1), plays(T,D+2).
bad(1,f45,T,D) :- team(T), check(D,4), 4 #count{ E : plays(T,E), E >= D, E <= D+4 }.
% 4. A home game and a road game in every 16 nights.
bad(1,noh,T,D) :- team(T), check(D,15), #count{ E : home(T,E), E >= D, E <= D+15 } = 0.
bad(1,noa,T,D) :- team(T), check(D,15), #count{ E : away(T,E), E >= D, E <= D+15 } = 0.
% 5. No more than four nights off, except around the All-Star break.
near_break(D) :- day(D), break_day(E), E >= D-1, E <= D+5.
bad(1,rest,T,D) :- team(T), check(D,4), not near_break(D), #count{ E : plays(T,E), E >= D, E <= D+4 } = 0.
% 6. Rematches at least five nights apart.
meet(X,Y,D) :- on(X,Y,D), X < Y.
meet(X,Y,D) :- on(Y,X,D), X < Y.
moved(X,Y) :- free(X,Y,_), X < Y.
moved(X,Y) :- free(Y,X,_), X < Y.
bad(1,rem,(X,Y),(D1,D2)) :- moved(X,Y), meet(X,Y,D1), meet(X,Y,D2), D1 < D2, D2 - D1 < 5.
% 8. At least four games on every night with basketball.
games(D,N) :- slot(D), N = #count{ H,A : on(H,A,D) }.
bad(1,slate,D,N) :- games(D,N), N < 4.

#minimize { W,K,X,D : bad(W,K,X,D) }.

% Start the search from the current dates.
#heuristic on(H,A,D) : cur(H,A,D). [1, true]

#show on/3.
