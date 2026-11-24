# sample `validity` (254 rows)

Is `full` (B = A, A's exact context) as good as Agent A itself?  Sampled from the WRITE set, NOT the
              main set: the main set is selected on A's success, so any re-run scores below 100% there even with a
              perfect pipeline (regression to the mean). Unit = conversation: for every (A model, domain) we draw
              up to 4 conversations where A PASSED and 4 where A FAILED and keep all of their write-set cuts
              (early/mid/pre_commit stay paired). v1 drew 8 at random: for GLM that gave 0 passes in airline and
              retail and 8/8 in telecom, so it could not test either direction. Column `weight` re-weights each
              (model, domain, A outcome) stratum to its share in the write set, for the overall rate.
