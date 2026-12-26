- LM no longer divides its damping by ten after a run of steps that went past the minimum (WP-2017). The rule is condition
  (ii) in equation (9) of Coelho (2018). On a synthetic problem from that paper it stalled the fit at its evaluation
  limit, where 13 evaluations now reach the minimum. A good start of a Rietveld fit rarely met it. Of 1 227 fits measured
  over 18 patterns, good and bad starts together, 31 used it. Repeated without it on this version, where 28 of them still
  met it, 21 end at the same χ², five end lower and two higher. Those seven are Le Bail fits, or calibrations started far
  from the answer. The 31 took 4 % fewer evaluations. There is no setting to restore the rule.
