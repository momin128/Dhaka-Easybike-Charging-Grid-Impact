"""Redraw the charging-profile comparison and the DPDC feeder map without version labels."""
import json, math, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import Polygon
from matplotlib.colors import BoundaryNorm
p1=pd.read_csv('output/profiles_15min.csv'); p2=pd.read_csv('output/survey_model/profiles_15min.csv'); p1m=pd.read_csv('output/fleet_1M/profiles_15min.csv'); p2m=pd.read_csv('output/survey_model_1M/profiles_15min.csv')
g=pd.read_csv('output/grid_comparison_hourly.csv')
x=[i/4 for i in range(96)]
fig,ax=plt.subplots(figsize=(10,4.6))
ax.plot(x,p1.uncontrolled_MW,color='#999',lw=2,ls='--',label='Assumed timing, 2 M (plug-in 21:00-24:00, constant power)')
ax.plot(x,p2.uncontrolled_MW,color='#A84B0F',lw=2.4,label='Survey-based, 2 M (surveyed timing, measured curve)')
ax.plot(x,p1m.uncontrolled_MW,color='#bbb',lw=1.5,ls=':',label='Assumed timing, 1 M')
ax.plot(x,p2m.uncontrolled_MW,color='#2B4FD6',lw=2.2,label='Survey-based, 1 M')
ax.plot(x,p2.timer_from_23h_MW,color='#1F6E54',lw=1.6,ls='-.',label='Survey-based, 2 M, timer from 23:00')
ax.set_xlim(0,24); ax.set_xticks(range(0,25,3)); ax.set_xlabel('hour'); ax.set_ylabel('easy-bike charging load, MW'); ax.grid(alpha=.3)
ax2=ax.twinx(); ax2.fill_between(g.hour+0.5,g.national_demand_MW,color='#172440',alpha=.07,step='mid'); ax2.set_ylabel('national demand, MW (PGCB, shaded)'); ax2.set_ylim(0,g.national_demand_MW.max()*1.25)
ax.legend(fontsize=8,loc='upper center'); ax.set_title('Dhaka easy-bike charging load: assumed timing against surveyed timing and measured charge curve')
fig.tight_layout(); fig.savefig('output/survey_model/fig_profiles_assumed_vs_survey.png',dpi=150)

fd=pd.read_csv('output/survey_model/dpdc_feeder_load.csv',dtype={'feeder':str}).set_index('feeder')
fp=json.load(open('raw/dpdc_gis/feeder_polygons.geojson'))
th=json.load(open('data/thanas.geojson',encoding='utf-8'))
fig,axs=plt.subplots(1,2,figsize=(13,8.6))
bounds=[0,10,20,50,100,300]; cmap=plt.get_cmap('YlOrRd',len(bounds)-1); norm=BoundaryNorm(bounds,cmap.N)
for ax,col,ttl in [(axs[0],'easybike_peak_MW','Easy-bike peak per DPDC feeder, MW (2 M fleet)'),(axs[1],'easybike_pct_of_dt_capacity','Easy-bike peak as % of feeder transformer capacity')]:
    pats=[];vals=[]
    for f in fp['features']:
        gg=f['geometry']; fid=str(f['properties']['FeederID'])
        if not gg or fid not in fd.index: continue
        rings=[gg['coordinates'][0]] if gg['type']=='Polygon' else [p[0] for p in gg['coordinates']]
        for r in rings: pats.append(Polygon(r,closed=True)); v=fd.loc[fid,col]; vals.append(v.iloc[0] if isinstance(v,pd.Series) else v)
    if col=='easybike_peak_MW':
        pc=PatchCollection(pats,cmap='YlOrRd',edgecolor='#888',linewidth=0.15); pc.set_array(vals); pc.set_clim(0,12)
    else:
        pc=PatchCollection(pats,cmap=cmap,norm=norm,edgecolor='#888',linewidth=0.15); pc.set_array(vals)
    ax.add_collection(pc)
    for f in th['features']:
        gg=f['geometry']; rings=[gg['coordinates'][0]] if gg['type']=='Polygon' else [p[0] for p in gg['coordinates']]
        for r in rings: xs,ys=zip(*r); ax.plot(xs,ys,color='#172440',lw=0.4)
    ax.set_xlim(90.33,90.52); ax.set_ylim(23.66,23.90); ax.set_aspect(1/math.cos(23.78*math.pi/180)); ax.set_title(ttl,fontsize=10)
    fig.colorbar(pc,ax=ax,shrink=0.55)
fig.suptitle('Real DPDC feeder areas (public GIS) with modelled easy-bike charging peak, survey-based model\nSouth Dhaka only (DPDC); north Dhaka (DESCO) has no public feeder map. Thana outlines in navy.',fontsize=10)
fig.text(0.01,0.01,'Load: thana peak x share of thana inside DPDC feeder areas, spread over DPDC transformers by kVA (Kersting allocation). Capacity: summed transformer kVA x pf 0.9. Base load not included.',fontsize=7)
fig.tight_layout(rect=(0,0.02,1,0.95)); fig.savefig('output/survey_model/fig_dpdc_feeders.png',dpi=140); print('saved')
