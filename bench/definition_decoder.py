"""Show which definition mistake produces which plausible churn rate (West, 2026-Q3)."""
import sys; sys.path.insert(0,'src')
from pca.platforms import *
print(dbsql("DESCRIBE pca_gov.churn_metrics")['rows'][:3])
# which definitions produce which plausible number
R="'West'"; S="TIMESTAMP '2026-07-01T00:00:00Z'"; E="TIMESTAMP '2026-10-01T00:00:00Z'"
act=lambda t:f"(SELECT DISTINCT s.customer_id FROM pca_lab.fact_subscriptions s JOIN pca_lab.customer_region_history h ON h.customer_id=s.customer_id AND h.region_name={R} AND h.valid_from<{t} AND (h.valid_to IS NULL OR h.valid_to>={t}) WHERE s.start_ts<{t} AND (s.end_ts IS NULL OR s.end_ts>={t}))"
coh=f"(SELECT customer_id,is_churned,churn_ts FROM pca_gov.customer_quarter_snapshot WHERE region_at_start={R} AND quarter_id='2026-Q3')"
ev=f"pca_lab.fact_churn WHERE region_at_event={R} AND event_ts>={S} AND event_ts<{E}"
D={
 "contract v1.0":(f"SELECT sum(is_churned) FROM {coh}",f"SELECT count(*) FROM {coh}"),
 "all churn events in the quarter (duplicates kept)":(f"SELECT count(*) FROM {ev}",f"SELECT count(*) FROM {coh}"),
 "distinct churners, no opening-cohort filter":(f"SELECT count(DISTINCT customer_id) FROM {ev}",f"SELECT count(*) FROM {coh}"),
 "contract numerator, closing population":(f"SELECT sum(is_churned) FROM {coh}",f"SELECT count(*) FROM {act(E)}"),
 "distinct churners over closing population (legacy report)":(f"SELECT count(DISTINCT customer_id) FROM {ev}",f"SELECT count(*) FROM {act(E)}"),
 "stale release R0":("SELECT sum(is_churned) FROM pca_gov.customer_quarter_snapshot VERSION AS OF 0 WHERE region_at_start='West' AND quarter_id='2026-Q3'","SELECT count(*) FROM pca_gov.customer_quarter_snapshot VERSION AS OF 0 WHERE region_at_start='West' AND quarter_id='2026-Q3'"),
 "any subscription line ended":(f"SELECT count(DISTINCT s.customer_id) FROM pca_lab.fact_subscriptions s JOIN {coh} c USING(customer_id) WHERE s.end_ts>={S} AND s.end_ts<{E}",f"SELECT count(*) FROM {coh}"),
 "fiscal Q3 (Jan-Mar 2026)":("SELECT sum(is_churned) FROM pca_gov.customer_quarter_snapshot WHERE region_at_start='West' AND quarter_id='2026-Q1'","SELECT count(*) FROM pca_gov.customer_quarter_snapshot WHERE region_at_start='West' AND quarter_id='2026-Q1'"),
 "region taken at the churn event, opening cohort of any region":(f"SELECT count(DISTINCT e.customer_id) FROM (SELECT * FROM {ev}) e JOIN pca_gov.customer_quarter_snapshot c ON c.customer_id=e.customer_id AND c.quarter_id='2026-Q3'",f"SELECT count(*) FROM {coh}"),
 "midnight boundary included (<= Oct 1)":(f"SELECT sum(is_churned)+(SELECT count(DISTINCT customer_id) FROM pca_lab.fact_churn WHERE event_ts={E} AND region_at_event='West') FROM {coh}",f"SELECT count(*) FROM {coh}"),
}
out=[]
for k,(n,d) in D.items():
    a=int(list(dbsql(n)['rows'][0].values())[0]); b=int(list(dbsql(d)['rows'][0].values())[0]); out.append({"definition":k,"numerator":a,"denominator":b,"percent":round(100*a/b,4)}); print(out[-1])
x=dbsql(f"SELECT count(*) FROM (SELECT DISTINCT e.customer_id FROM (SELECT * FROM {ev}) e JOIN pca_gov.customer_quarter_snapshot c ON c.customer_id=e.customer_id AND c.quarter_id='2026-Q3') a LEFT ANTI JOIN (SELECT * FROM {coh} WHERE is_churned=1) b USING(customer_id)")['rows'][0]; print('wrong ids behind matching count',x)
json.dump({"rows":out,"wrong_ids_in_matching_count":int(list(x.values())[0])},open('results/definition_decoder.json','w'),indent=1)

