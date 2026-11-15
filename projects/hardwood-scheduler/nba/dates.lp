% ============================================================
%  THE RULES · every bylaw for dating 1,230 games, as hard constraints
%  Input: the league facts, plus
%    left(H,A,N)  H hosts A N times in nights first..last
%    cupleft(H,A) that pair's Cup game falls in nights first..last
%    past(H,A,D)  games already on the calendar
%  Output: on(H,A,D), "H hosts A on day D".
%
%  generate.py uses this file as the final word: with every game passed in
%  as past/3 (and first=1, last=days), clingo confirms the finished season
%  breaks no rule anywhere. It can also date games itself, but one solve
%  over the whole season is too big to finish, which is why the schedule is
%  drafted by draft.py and repaired stretch by stretch with repair.lp.
% ============================================================

#const home_b2b = 1.     % the house rule: -c home_b2b=0 turns it off
#const first = 1.
#const last = days.
#defined past/3. #defined left/3. #defined cupleft/2.

playable(D) :- day(D), not dark(D), not cup_ko(D).
open(D) :- playable(D), D >= first, D <= last.
% A stretch of K+1 nights starting on D that the window can still change.
check(D,K) :- day(D), K = 0..15, D+K >= first, D+K <= last.

% The one choice: which of H's remaining home games against A land in the window.
on(H,A,D) :- past(H,A,D).
{ on(H,A,D) : open(D) } N :- left(H,A,N).
% The window that reaches the final Sunday has to place everything.
:- last = days, left(H,A,N), #count{ D : on(H,A,D), open(D) } != N.

home(H,D) :- on(H,_,D).
away(A,D) :- on(_,A,D).
plays(T,D) :- home(T,D).
plays(T,D) :- away(T,D).
games(D,N) :- open(D), N = #count{ H,A : on(H,A,D) }.

% 1. One game a night.
:- team(T), open(D), 2 #count{ h,A : on(T,A,D) ; a,H : on(H,T,D) }.

% 2. THE HOUSE RULE: back-to-backs only at home. If a team plays two nights
%    running, both games are in its own building.
:- home_b2b = 1, check(D,1), plays(T,D), away(T,D+1).
:- home_b2b = 1, check(D,1), away(T,D), plays(T,D+1).

% 3. No three games in three nights, and no four in five (an NBA rule since 2017-18).
:- check(D,2), plays(T,D), plays(T,D+1), plays(T,D+2).
:- team(T), check(D,4), 4 #count{ E : plays(T,E), E >= D, E <= D+4 }.

% 4. Road trips and homestands: every 16 days hold at least one home game
%    and at least one road game.
:- team(T), check(D,15), #count{ E : home(T,E), E >= D, E <= D+15 } = 0.
:- team(T), check(D,15), #count{ E : away(T,E), E >= D, E <= D+15 } = 0.

% 5. No more than four nights off in a row, except across the All-Star break.
near_break(D) :- day(D), break_day(E), E >= D-1, E <= D+5.
:- team(T), check(D,4), not near_break(D),
   #count{ E : plays(T,E), E >= D, E <= D+4 } = 0.

% 6. Rematches: the same two teams don't meet twice within five nights.
meet(X,Y,D) :- on(X,Y,D), X < Y.
meet(X,Y,D) :- on(Y,X,D), X < Y.
:- meet(X,Y,D1), meet(X,Y,D2), D1 < D2, D2 - D1 < 5, D2 >= first.

% 7. NBA Cup group nights (Tuesdays and Fridays in November) belong to the Cup:
%    every Cup game lands on one, and nothing else does.
last_cup(L) :- L = #max{ D : cup_night(D) }.
:- on(H,A,D), open(D), cup_night(D), not cupleft(H,A).
:- cupleft(H,A), #count{ D : on(H,A,D), open(D), cup_night(D) } > 1.
%    A Cup game is one of the pair's regular meetings, so hold one back for it.
:- cupleft(H,A), left(H,A,N), #count{ D : on(H,A,D), open(D), not cup_night(D) } >= N.
:- cupleft(H,A), last_cup(L), L <= last, #count{ D : on(H,A,D), open(D), cup_night(D) } != 1.

% 8. Every night with basketball has at least four games, so there's always a slate.
:- games(D,N), N < 4, D > 1.

% 9. Tradition. Two games on Opening Night. Five on Christmas. Eight on MLK Day.
%    All thirty teams on the final Sunday.
:- games(1,N), N != 2.
:- christmas(D), games(D,N), N != 5.
:- mlk(D), games(D,N), N != 8.
:- games(days,N), N != 15.

#show on/3.
