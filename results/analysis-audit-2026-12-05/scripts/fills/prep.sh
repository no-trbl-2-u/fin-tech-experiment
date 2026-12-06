R=/home/user/fin-tech-experiment
D=/tmp/claude-0/s/334031442525/scratchpad/audit/fills/data
awk -F, 'NR==1||$1<="2024-12-02"' $R/data/verified/qqq_daily.csv > $D/qqq.csv
awk -F, 'NR==1||$1<="2024-12-02"' $R/data/verified/spy_daily.csv > $D/spy.csv
awk -F, 'NR==1||$1<="2015-12-31"' $R/data/long/nasdaq100_daily.csv > $D/ndx_long.csv
awk -F, 'NR==1||$1<="2015-12-31"' $R/data/long/us_market_daily.csv > $D/mkt_long.csv
wc -l $D/*; tail -1 $D/qqq.csv $D/ndx_long.csv
