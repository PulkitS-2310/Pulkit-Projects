"""Generate an offline Plotly dashboard from existing COMS4740 experiment CSVs.
Place this script in the project root. No model training or command execution.
"""
from pathlib import Path
import html
import re
import importlib.util
import pandas as pd
import plotly.graph_objects as go
from plotly.io import to_html

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / 'results'
DATA = ROOT / 'processed_data'
OUT = RESULTS / 'interactive_dashboard.html'
METRICS = ['Accuracy', 'Precision', 'Recall', 'F1-score']
COLORS = {'Perceptron':'#8B5CF6','Logistic Regression':'#0D9488','Linear SVM':'#2563EB', 'Benign':'#2563EB','Malicious':'#E07A38'}
sections = []
missing = []

def read(name):
    path = RESULTS / name
    if not path.exists():
        missing.append(name)
        return None
    return pd.read_csv(path, keep_default_na=False)

def add(title, description, fig):
    fig.update_layout(template='plotly_white', autosize=True, height=540,
                      margin=dict(l=65,r=30,t=100,b=120),
                      font=dict(family='Arial',size=13),
                      legend=dict(orientation='h',y=1.12),
                      title=dict(text=title,x=0.02), hoverlabel=dict(namelength=-1))
    sections.append((title, description, fig))

def metric_bars(title, description, df, category='Features', group='Model', metrics=METRICS, horizontal=False):
    metrics = [m for m in metrics if m in df.columns]
    if not metrics or df.empty: return
    fig = go.Figure()
    groups = list(df[group].unique())
    for mi, metric in enumerate(metrics):
        for g in groups:
            d = df[df[group]==g]
            val = pd.to_numeric(d[metric])*100
            custom = d[[m for m in METRICS if m in d]].apply(pd.to_numeric).to_numpy()*100
            label = d[category].astype(str)
            fig.add_bar(name=str(g), x=val if horizontal else label, y=label if horizontal else val,
                        orientation='h' if horizontal else 'v', visible=mi==0,
                        marker_color=COLORS.get(g, '#64748B' if g=='Baseline' else None),
                        text=[f'{v:.2f}%' for v in val], textposition='outside',cliponaxis=False,
                        hovertemplate='%{y}<br>'+metric+': %{x:.2f}%<extra>%{fullData.name}</extra>' if horizontal else '%{x}<br>'+metric+': %{y:.2f}%<extra>%{fullData.name}</extra>')
    buttons=[]
    for i,m in enumerate(metrics):
        axis = 'xaxis' if horizontal else 'yaxis'
        buttons.append(dict(label=m, method='update', args=[{'visible':[j//len(groups)==i for j in range(len(fig.data))]}, {axis+'.title.text':m+' (%)','title.text':title+' — '+m}]))
    fig.update_layout(barmode='group', updatemenus=[dict(buttons=buttons,x=1,y=1.20,xanchor='right')])
    if horizontal: fig.update_xaxes(range=[0,108],title=metrics[0]+' (%)'); fig.update_yaxes(autorange='reversed')
    else: fig.update_yaxes(range=[0,108],title=metrics[0]+' (%)'); fig.update_xaxes(tickangle=-20)
    add(title,description,fig)

# 1. Dataset composition: real labels from saved partitions.
counts=[]
for name, file in [('Training','train_70.csv'),('Validation','validation_15.csv'),('Testing','test_15.csv')]:
    path=DATA/file
    if path.exists():
        d=pd.read_csv(path,usecols=['Label'])['Label'].value_counts()
        counts.append((name,int(d.get(0,0)),int(d.get(1,0))))
    else: missing.append('processed_data/'+file)
if counts:
    fig=go.Figure()
    for i,label in [(1,'Benign'),(2,'Malicious')]:
        fig.add_bar(name=label,x=[r[0] for r in counts],y=[r[i] for r in counts],marker_color=COLORS[label],text=[r[i] for r in counts],textposition='auto',hovertemplate='%{x}: %{y:,}<extra>%{fullData.name}</extra>')
    fig.update_layout(barmode='group',yaxis_title='Commands')
    add('Dataset distribution','Class imbalance across the three saved partitions.',fig)
    fig=go.Figure()
    for j,r in enumerate(counts):
        fig.add_pie(labels=['Benign','Malicious'],values=r[1:],visible=j==0,marker_colors=[COLORS['Benign'],COLORS['Malicious']],textinfo='label+percent',hole=.35)
    fig.update_layout(updatemenus=[dict(buttons=[dict(label=r[0],method='update',args=[{'visible':[k==j for k in range(len(counts))]},{'title.text':'Class composition — '+r[0]}]) for j,r in enumerate(counts)],x=1,y=1.15)])
    add('Class composition','Choose a dataset to see its class proportions.',fig)

baseline=read('baseline_reproduced.csv')
if baseline is not None: metric_bars('Baseline models','Nine text-only validation configurations.',baseline,metrics=['F1-score','Accuracy','Precision','Recall'])
near=read('near_duplicate_experiment.csv')
if near is not None:
    fig=go.Figure()
    labels=near['Model']+' | '+near['Features']
    for m,c in [('Original F1','#64748B'),('Filtered F1','#0D9488')]:
        fig.add_bar(name=m,x=labels,y=near[m]*100,marker_color=c,text=[f'{v*100:.2f}%' for v in near[m]],textposition='outside',hovertemplate='%{x}<br>F1: %{y:.2f}%<extra>%{fullData.name}</extra>')
    fig.update_layout(barmode='group',yaxis=dict(title='F1-score (%)',range=[0,108]),xaxis_tickangle=-30)
    add('Near-duplicate sensitivity','Original vs. filtered validation; filtering changes class composition.',fig)
num=read('numerical_feature_results.csv')
if num is not None and baseline is not None:
    best=baseline.sort_values('F1-score',ascending=False).drop_duplicates('Model').copy(); best['Features']='Best text-only (by F1)'
    metric_bars('Numerical vs. textual features','Best text-only configuration per algorithm compared with numerical-only features.',pd.concat([best,num]),metrics=['F1-score','Accuracy','Precision','Recall'])
combined=read('combined_feature_results.csv')
if combined is not None and baseline is not None:
    metric_bars('Combined feature comparison','Original and numerical-augmented features on the same validation set.',pd.concat([baseline,combined]),metrics=['F1-score','Accuracy','Precision','Recall'])
tuned=read('hyperparameter_tuning_results.csv')
if tuned is not None:
    top=tuned.sort_values('F1-score',ascending=False).head(10).copy()
    top['Configuration']=top.apply(lambda r:f"{r['Model']} | {r['Features']} | C={r['C']} | w={r['Numerical Weight']} | class={r['Class Weight']}",axis=1)
    metric_bars('Top 10 tuned configurations','Ranked by validation F1; dropdown changes displayed metric, not ranking.',top,category='Configuration',metrics=['F1-score','Accuracy','Precision','Recall'],horizontal=True)
    sections[-1][2].update_layout(height=680,margin=dict(l=340,r=40,t=100,b=70))
    # A second view with a model selector, all four metrics in hover.
    fig=go.Figure(); names=list(tuned['Model'].unique())
    for i,name in enumerate(names):
        d=tuned[tuned['Model']==name].sort_values('F1-score',ascending=False).head(10)
        labels=d.apply(lambda r:f"{r['Features']} | C={r['C']} | w={r['Numerical Weight']} | {r['Class Weight']}",axis=1)
        fig.add_bar(x=d['F1-score']*100,y=labels,orientation='h',name=name,visible=i==0,marker_color=COLORS.get(name),customdata=d[['Accuracy','Precision','Recall']].to_numpy()*100,hovertemplate='%{y}<br>F1: %{x:.2f}%<br>Accuracy: %{customdata[0]:.2f}%<br>Precision: %{customdata[1]:.2f}%<br>Recall: %{customdata[2]:.2f}%<extra></extra>')
    fig.update_layout(updatemenus=[dict(buttons=[dict(label=n,method='update',args=[{'visible':[j==i for j in range(len(names))]},{'title.text':'Tuning — '+n}]) for i,n in enumerate(names)],x=1,y=1.16)],xaxis=dict(range=[0,100],title='F1-score (%)'),yaxis=dict(autorange='reversed'))
    add('Tuning by algorithm','Select an algorithm to see its ten highest-F1 configurations.',fig); sections[-1][2].update_layout(margin=dict(l=300,r=30,t=100,b=60))
threshold=read('threshold_tuning_results.csv')
if threshold is not None:
    d=threshold.copy(); d['Threshold']=d['Threshold'].map(lambda x:f'{x:.2f}'); d['Model']='Logistic Regression'
    metric_bars('Decision threshold comparison','All 19 validation thresholds; select a metric to inspect the trade-off.',d,category='Threshold',metrics=['F1-score','Precision','Recall','Accuracy'])
final=read('final_test_results.csv')
if final is not None:
    d=final.copy(); d['Configuration']=d['Model']; d['Algorithm']=d['Model'].map(lambda n:'Linear SVM' if 'SVM' in n else 'Logistic Regression')
    metric_bars('Final test performance','Four configurations fixed before testing; threshold 0.35 is the primary model.',d,category='Configuration',group='Algorithm',metrics=['F1-score','Accuracy','Precision','Recall'])
    fig=go.Figure()
    for key,label,c in [('FP','False positives','#E07A38'),('FN','False negatives','#8B5CF6')]:
        fig.add_bar(name=label,x=final['Model'],y=final[key],marker_color=c,text=final[key],textposition='outside')
    fig.update_layout(barmode='group',yaxis_title='Number of errors',xaxis_tickangle=-20)
    add('Classification errors','False alarms versus missed malicious commands on the reserved test partition.',fig)
    fig=go.Figure()
    for i,r in final.iterrows():
        fig.add_heatmap(z=[[r['TN'],r['FP']],[r['FN'],r['TP']]],x=['Benign','Malicious'],y=['Benign','Malicious'],texttemplate='%{z}',colorscale='Blues',visible=i==0,showscale=False,hovertemplate='Actual %{y}<br>Predicted %{x}<br>Count %{z}<extra></extra>')
    fig.update_layout(updatemenus=[dict(buttons=[dict(label=n,method='update',args=[{'visible':[j==i for j in range(len(final))]},{'title.text':'Confusion matrix — '+n}]) for i,n in enumerate(final['Model'])],x=1,y=1.15)],xaxis_title='Predicted class',yaxis=dict(title='Actual class',autorange='reversed'))
    add('Confusion matrices','Select a frozen test configuration.',fig)
# Progression, kept separate from testing.
progress=[]
for title,df,col in [('Baseline',baseline,'F1-score'),('Numerical only',num,'F1-score'),('Text + numerical',combined,'F1-score'),('Hyperparameter tuning',tuned,'F1-score'),('Threshold tuning',threshold,'F1-score')]:
    if df is not None: progress.append((title,float(df[col].max())*100))
if progress:
    fig=go.Figure(go.Bar(x=[p[0] for p in progress],y=[p[1] for p in progress],marker_color='#0D9488',text=[f'{p[1]:.2f}%' for p in progress],textposition='outside'))
    fig.update_yaxes(range=[0,108],title='Best validation F1 (%)')
    add('Validation experiment progression','Best score in each experimental stage; not a test-set comparison.',fig)

RESULTS.mkdir(exist_ok=True)
if not sections: raise SystemExit('No input CSVs found. Place script in project root.')
nav=''.join(f'<a href="#chart{i}">{html.escape(t)}</a>' for i,(t,_,_) in enumerate(sections))
parts=['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>COMS4740 Interactive Results</title><style>body{font:15px Arial,sans-serif;background:#f1f5f9;color:#172033;margin:0}main{max-width:1250px;margin:auto;padding:24px}header{background:#14263f;color:white;padding:30px;border-radius:12px}nav{display:flex;flex-wrap:wrap;gap:10px;margin:20px 0}nav a{color:#164e76;background:white;padding:9px 12px;border-radius:6px;text-decoration:none}section{background:white;margin:18px 0;padding:18px;border-radius:12px;box-shadow:0 1px 5px #dce3eb}p{line-height:1.5}small{color:#475569}</style></head><body><main><header><h1>Malicious command detection</h1><p>COM S 4740 / 5740 · Interactive experimental dashboard</p><p>Validation and reserved test results are reported separately.</p></header><nav>'+nav+'</nav>']
if missing: parts.append('<section><b>Missing inputs (corresponding graphs omitted):</b> '+html.escape(', '.join(missing))+'</section>')
for i,(title,desc,fig) in enumerate(sections):
    parts.append(f'<section id="chart{i}"><p>{html.escape(desc)}</p>'+to_html(fig,full_html=False,include_plotlyjs=True if i==0 else False,config={'responsive':True,'displaylogo':False,'toImageButtonOptions':{'format':'png','scale':3,'filename':f'coms4740_chart_{i+1}'}})+'</section>')
parts.append('<section><small>All results are single-split measurements; no standard deviations are available. The test partition comes from a previously explored data pool and is not an external validation dataset. No commands are executed.</small></section></main></body></html>')
OUT.write_text('\n'.join(parts),encoding='utf-8')
print(f'Created {len(sections)} interactive charts: {OUT}')
if missing: print('Missing inputs:', ', '.join(missing))

# Export individual interactive charts and every dropdown view as static PNG.
INTERACTIVE = RESULTS / "interactive_graphs"
FIGURES = RESULTS / "report_figures"
INTERACTIVE.mkdir(exist_ok=True)
FIGURES.mkdir(exist_ok=True)

def slug(text):
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_")

exported_html = 0
exported_png = 0
export_errors = []
can_export_png = importlib.util.find_spec("kaleido") is not None
manifest = []
for i, (title, description, fig) in enumerate(sections, 1):
    stem = f"{i:02d}_{slug(title)}"
    config = {"responsive": True, "displaylogo": False,
              "toImageButtonOptions": {"format": "png", "scale": 3, "filename": stem}}
    html_path = INTERACTIVE / f"{stem}.html"
    fig.write_html(str(html_path), include_plotlyjs=True, full_html=True, config=config)
    exported_html += 1
    menus = fig.layout.updatemenus
    buttons = list(menus[0].buttons) if menus else []
    views = [(str(b.label), b.args) for b in buttons] if buttons else [("", None)]
    for label, args in views:
        name = stem + (f"_{slug(label)}" if label else "")
        png_path = FIGURES / f"{name}.png"
        status = "not exported"
        if can_export_png:
            try:
                static = go.Figure(fig)
                if args:
                    trace_update, layout_update = args
                    visibility = trace_update.get("visible")
                    if visibility is not None:
                        for trace, visible in zip(static.data, visibility):
                            trace.visible = visible
                    static.update_layout({k.replace(".", "_"): v for k, v in layout_update.items()})
                static.update_layout(updatemenus=[], autosize=False, width=1400)
                if title in ("Near-duplicate sensitivity", "Combined feature comparison", "Final test performance", "Classification errors"):
                    static.update_layout(height=700, margin=dict(b=190))
                static.write_image(str(png_path), scale=2)
                exported_png += 1
                status = "exported"
            except Exception as exc:
                export_errors.append(f"{name}: {exc}")
                # Avoid repeatedly launching Chrome if the first export fails.
                if exported_png == 0:
                    can_export_png = False
        manifest.append({"Chart": title, "View": label or "Default",
                         "HTML": str(html_path.relative_to(RESULTS)),
                         "PNG": str(png_path.relative_to(RESULTS)), "PNG status": status})

pd.DataFrame(manifest).to_csv(RESULTS / "graph_export_manifest.csv", index=False)
print(f"Exported {exported_html} standalone interactive HTML charts: {INTERACTIVE}")
print(f"Exported {exported_png} PNG views: {FIGURES}")
if export_errors:
    print("PNG export errors:")
    for error in export_errors:
        print(error)
if exported_png < len(manifest):
    print("Some PNGs were not exported. Install kaleido and ensure Chrome is available, then rerun.")
    print("The HTML files remain usable. See graph_export_manifest.csv for details.")
