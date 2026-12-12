"""Run real-agency DFR inputs through the calculator's subscription-option math (ported from the artifact)."""
import csv, json
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

BASE = dict(growth=0, years=3, opc=1.25, mins=30, nod=10, part=50, rate=77, ot=10, otm=1.5, real=50,
            miles=2, mrate=0.725, psal=0, pben=0, pfte=100, pinc=100, train=0, esc=3,
            fee=250000, feeEsc=0, grant=0, gyrs=0, disc=4)

def run(p):
    eff = p['nod']/100 + (1-p['nod']/100)*p['part']/100
    cum = npv = 0; payback = None; T = dict(calls=0, hrs=0, ben=0, cost=0, net=0, ot=0, on=0, veh=0)
    for y in range(int(p['years'])):
        calls = round(p['calls']*(1+p['growth']/100)**y)
        hrs = calls*p['opc']*eff*p['mins']/60; otH = hrs*p['ot']/100; onH = hrs-otH
        ot = otH*p['rate']*p['otm']; on = onH*p['rate']*p['real']/100; veh = calls*p['opc']*eff*p['miles']*p['mrate']
        ben = ot+on+veh
        pilot = p['psal']*(1+p['pben']/100)*p['pfte']/100*p['pinc']/100*(1+p['esc']/100)**y
        cost = p['fee']*(1+p['feeEsc']/100)**y + pilot + (p['train'] if y == 0 else 0) - (p['grant'] if y < p['gyrs'] else 0)
        net = ben-cost; cum += net; npv += net/(1+p['disc']/100)**(y+1)
        if payback is None and cum >= 0: payback = y+1
        for k, v in dict(calls=calls, hrs=hrs, ben=ben, cost=cost, net=net, ot=ot, on=on, veh=veh).items(): T[k] += v
    T.update(eff=eff, roi=T['net']/T['cost'] if T['cost'] > 0 else 0, npv=npv, payback=payback)
    T['ben_per_call'] = T['ben']/T['calls']; T['cost_per_call'] = T['cost']/T['calls']
    T['cost_per_hr_avoided'] = T['cost']/T['hrs'] if T['hrs'] else None
    # factor needed to break even, all else equal
    per_eff = T['ben']/eff if eff else 0
    T['breakeven_eff'] = T['cost']/per_eff if per_eff else None
    return T

# Agency inputs. Each value: (value, basis) where basis is 'reported', 'derived', 'benchmark', 'assumption', 'default'.
AG = json.load(open('data/roi-test/agencies.json'))

SCEN = {
  'S1 Calculator defaults for unknowns': dict(opc=1.25, mins=30, part=50, real=50),
  'S2 Evidence-based (documented no-dispatch only)': dict(opc=1.5, mins=28, part=0, real=50),
  'S3 Cash only (S2 with 0% on-duty realization)': dict(opc=1.5, mins=28, part=0, real=0),
}

rows = []
for a in AG:
    for sname, s in SCEN.items():
        p = dict(BASE); p.update({k: v[0] for k, v in a['inputs'].items()}); p.update(s)
        T = run(p)
        rows.append(dict(agency=a['name'], scenario=sname, dfr_calls_y1=p['calls'], no_dispatch_pct=p['nod'],
            officers_per_call=p['opc'], mins_per_call=p['mins'], partial_avoid_pct=p['part'], realization_pct=p['real'],
            loaded_rate=p['rate'], annual_vendor_cost=p['fee'], annual_staff_cost=p['psal'],
            eff_factor=round(T['eff'], 3), officer_hours_avoided_3yr=round(T['hrs']), benefits_3yr=round(T['ben']),
            net_cost_3yr=round(T['cost']), net_benefit_3yr=round(T['net']), roi=round(T['roi'], 3), npv=round(T['npv']),
            payback=T['payback'] or 'not reached', benefit_per_call=round(T['ben_per_call'], 2),
            cost_per_call=round(T['cost_per_call'], 2),
            cost_per_officer_hour_avoided=round(T['cost_per_hr_avoided'], 2) if T['cost_per_hr_avoided'] else '',
            breakeven_avoidance_factor=round(T['breakeven_eff'], 2) if T['breakeven_eff'] else '',
            breakeven_dfr_calls_per_year=round(T['cost']/T['ben_per_call']/p['years']) if T['ben_per_call'] else '',
            total_cfs_context=p.get('total','')))

out = 'data/roi-test/'
with open(out+'dfr_model_runs.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

wb = Workbook(); hdr = Font(bold=True); fill = PatternFill('solid', fgColor='EAFAF2')
def sheet(ws, header, data, widths=None):
    ws.append(header)
    for c in ws[1]: c.font = hdr; c.fill = fill; c.alignment = Alignment(wrap_text=True, vertical='top')
    for r in data: ws.append(r)
    for i, h in enumerate(header, 1):
        ws.column_dimensions[get_column_letter(i)].width = (widths or {}).get(h, max(12, min(60, len(str(h))+2)))
    ws.freeze_panes = 'B2'

ws = wb.active; ws.title = 'Model runs'
sheet(ws, list(rows[0]), [list(r.values()) for r in rows], {'agency': 22, 'scenario': 44})
ws2 = wb.create_sheet('Agency inputs')
inp = []
for a in AG:
    for k, (v, basis, src, note) in a['inputs'].items():
        inp.append([a['name'], k, v, basis, note, src])
sheet(ws2, ['agency', 'calculator input', 'value used', 'basis', 'how derived / caveat', 'source URL'], inp,
      {'how derived / caveat': 70, 'source URL': 60, 'agency': 22})
ws3 = wb.create_sheet('Raw facts')
facts = json.load(open('data/roi-test/facts.json'))
sheet(ws3, ['agency', 'metric', 'value', 'period / as of', 'source URL'], facts, {'metric': 50, 'source URL': 70, 'agency': 22, 'period / as of': 24})
ws4 = wb.create_sheet('Scenarios')
sheet(ws4, ['scenario', 'what changes'], [
 ['S1 Calculator defaults for unknowns', 'Agency-reported calls, no-dispatch rate, costs and pay; everything not published uses the calculator example values (1.25 officers/call, 30 min, 50% partial avoidance on calls patrol still attends, 50% realization).'],
 ['S2 Evidence-based (documented no-dispatch only)', 'Officers/call 1.5 and 28 min from the Bend PD Matrix workload study (0.5 backup units per call, 28.2 min primary handling). Partial avoidance set to 0% because no agency publishes it, so only calls cleared with no patrol count.'],
 ['S3 Cash only', 'S2 with on-duty realization at 0%: only overtime and vehicle savings count as cash.'],
 ['All', '3-year horizon, 0% call growth (observed run rate), subscription option only, 4% discount rate, mileage 2 mi at $0.725. Staff costs entered as one annual amount in the pilot salary field with 0% benefits and 100% allocation.'],
], {'what changes': 120, 'scenario': 44})
wb.save(out+'dfr_real_agency_test.xlsx')
for r in rows: print(r['agency'][:14], r['scenario'][:3], 'eff', r['eff_factor'], 'hrs', r['officer_hours_avoided_3yr'], 'ben', r['benefits_3yr'], 'cost', r['net_cost_3yr'], 'ROI', r['roi'], 'c/hr', r['cost_per_officer_hour_avoided'], 'BE', r['breakeven_avoidance_factor'])

wb2 = __import__('openpyxl').load_workbook(out+'dfr_real_agency_test.xlsx')
ws5 = wb2.create_sheet('Findings', 0)
F5 = [
 ['1', 'Every agency comes out deeply negative on cash ROI (−70% to −99%) under every scenario. Annual program cost runs $0.5M–$1.9M; quantified officer-time benefit is $15–$21 per DFR call at best, against $50–$609 of cost per call.'],
 ['2', 'Break-even is out of reach with the current benefit logic: the avoidance factor would need to be 1.7x to 57x (i.e. over 100% of officer time) to pay off, or DFR call volume would need to be 28k–100k+ per year. Chula Vista would need more DFR calls than its total calls for service (~92k).'],
 ['3', 'Staffing is the cost the model under-weights. The example value (10% of one $120k pilot = ~$15.6k/yr) compares with Chula Vista\'s ~$1.5M/yr DFR unit including staff, Oceanside\'s ~$375k/yr pilot overtime, and a 24/7 seat in Cincinnati (~5 FTE, assumed). A staff headcount × loaded cost input would be more realistic.'],
 ['4', 'The 50% "partial avoidance" default is unsupported by any published source and nearly triples the benefit (S1 vs S2). Agencies publish only the no-dispatch rate (18.5% Chula Vista, 24% Cincinnati, 30% Oceanside, 41% Miami Beach). The example 10% no-dispatch rate is below all real figures.'],
 ['5', 'Officers per call × minutes (1.25 × 30 = 37.5 officer-min) is low against workload studies: Bend 28.2 min primary + 0.5 backup × 23.6 min ≈ 40 min on scene, 69 min with reports; Madison ≈ 67 min per reactive incident.'],
 ['6', 'The calculator\'s own example inputs also come out negative (3-yr ROI −30%, net −$195k), with a cost per DFR call (~$24) well below any real program here.'],
 ['7', 'What agencies cite as the value of DFR (response time ~97 s in Chula Vista, first on scene 61–83%, arrests assisted, officer safety, avoided K-9/helicopter use) sits outside the model\'s cash ROI. Cincinnati compares its fleet to ~$400k/yr helicopter upkeep; a cost-avoidance line (helicopter, K-9, overtime callouts) could be worth adding.'],
 ['Caveats', 'Published figures only; open data portals (CAD exports) could not be reached from this environment. Cost scope differs by agency (Chula Vista includes staff; Cincinnati may exclude radar/software). Orlando is prospective with assumed calls and no-dispatch rate. See Agency inputs for the basis of every number.'],
]
ws5.append(['#', 'Finding']); [setattr(c, 'font', hdr) for c in ws5[1]]
for r in F5: ws5.append(r)
ws5.column_dimensions['A'].width = 9; ws5.column_dimensions['B'].width = 140
for row in ws5.iter_rows(min_row=2):
    for c in row: c.alignment = Alignment(wrap_text=True, vertical='top')
wb2.save(out+'dfr_real_agency_test.xlsx')
