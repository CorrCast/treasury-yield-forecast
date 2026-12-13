"""Next-observation 10-year yield forecast. Python 3.10+."""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

PARAMS = ['Momentum weight','Reversion weight','Momentum multiplier',
          'Reversion multiplier','Dampener','Duration']
DEFAULTS = [.10,.25,.50,.20,.08,8.]
EPS = 1e-10  # basis points


def inputs(path=None):
    if not path:
        rng = np.random.default_rng(107)
        d = pd.DataFrame({'10Y':np.round(4+rng.normal(0,.06,957).cumsum(),2)},
                         index=pd.bdate_range('2022-12-27',periods=957))
    elif path.lower().endswith('.csv'):
        d = pd.read_csv(path,parse_dates=['Date'],index_col='Date')
    else:
        with pd.ExcelFile(path,engine='openpyxl') as f:
            cache = f.parse('Market Data',header=6,index_col=0,usecols='A:W')
            feed = f.parse('FRED DATA FEED',header=0)
        d = pd.DataFrame(index=cache.index)
        for j,col in enumerate(['2Y','5Y','10Y','30Y']):
            source = feed.iloc[:,[3*j,3*j+1]].dropna().set_index(feed.columns[3*j])
            d[col] = source.iloc[:,0].reindex(d.index).ffill()
            np.testing.assert_allclose(d[col],cache.iloc[:,j],rtol=0,atol=1e-10)
        d[PARAMS] = cache.iloc[:,15:21].values
        return d,cache
    for col,val in zip(PARAMS,DEFAULTS):
        if col not in d:
            d[col] = val
    return d,None


def model(d):
    if len(d)<7 or not d.index.is_monotonic_increasing or d.index.has_duplicates:
        raise ValueError('Provide at least seven distinct dates in increasing order')
    if not np.isfinite(d[['10Y']+PARAMS].values).all() or (d.Dampener<0).any():
        raise ValueError('Check yield and parameter values')
    o = d.copy()
    o.index.name = 'Date'
    y = d['10Y']
    o['Change'] = y.diff()*100
    o['Volatility'] = o.Change.rolling(5).std(ddof=1)
    o['Momentum'] = d['Momentum multiplier']*y.diff(5)*100/5
    mean = y.rolling(5).apply(lambda x: sum(x)/5,raw=True)
    o['Reversion'] = -d['Reversion multiplier']*(y-mean)*100
    mix = d['Momentum weight']*o.Momentum+d['Reversion weight']*o.Reversion
    o['Forecast'] = mix/(1+d.Dampener*o.Volatility)
    o['Next yield'] = y+o.Forecast/100
    o['Price pct'] = -d.Duration*o.Forecast/100
    o['Direction'] = np.sign(o.Forecast.mask(o.Forecast.abs()<EPS,0))
    o['Target date'] = o.index.to_series().shift(-1)
    o['Actual'] = o.Change.shift(-1)
    o['Error'] = o.Forecast-o.Actual
    return o.iloc[5:].copy()


def validate(d,o,cache):
    shock = d.copy()
    shock.iloc[-1,shock.columns.get_loc('10Y')] += .25
    np.testing.assert_allclose(model(shock).Forecast.iloc[:-1],o.Forecast.iloc[:-1])
    if cache is not None:
        for j,col in [(8,'Volatility'),(10,'Momentum'),(11,'Reversion'),(12,'Forecast'),
                      (13,'Next yield'),(14,'Price pct')]:
            np.testing.assert_allclose(o[col],cache.iloc[5:,j],rtol=0,atol=EPS,err_msg=col)
        material = o.Forecast.abs()>=EPS
        assert (o.Direction[material]==cache.iloc[5:,21][material]).all()
        o['Excel signal'] = cache.iloc[5:,21]


def metrics(z):
    a,f = z.Actual,z.Forecast
    mask = (a.abs()>EPS)&(f.abs()>EPS)
    return pd.Series({'N':len(z),'MAE':(a-f).abs().mean(),'Flat MAE':a.abs().mean(),
        'RMSE':np.sqrt(((a-f)**2).mean()),'Flat RMSE':np.sqrt((a*a).mean()),
        'Calls':mask.sum(),'Hits':(a[mask]*f[mask]>0).sum(),
        'Hit rate':(a[mask]*f[mask]>0).mean(),'Mean abs forecast':f.abs().mean()})


def report(o,label):
    z = o.dropna(subset=['Actual']).copy()
    stats = pd.DataFrame({'All':metrics(z),**{str(year):metrics(g) for year,g in
                         z.groupby(z['Target date'].dt.year)}}).T
    print(stats.T.to_string())
    print('Unchanged, neutral', (z.Actual.abs()<EPS).sum(),(z.Forecast.abs()<EPS).sum())
    print('Final forecast',o.index[-1],o.Forecast.iloc[-1])
    navy,teal,orange = '#183552','#007D74','#B34C22'
    fig,axes = plt.subplots(2,2,figsize=(14,8))
    fig.subplots_adjust(top=.79,left=.075,right=.96,bottom=.13,wspace=.24,hspace=.56)
    fig.text(.06,.92,'Treasury yields   /   Next-session forecast',fontsize=24,weight='bold',color=navy)
    fig.text(.06,.86,label+'    •    10-YEAR YIELD    •    '+str(len(z))+' SCORED OBSERVATIONS',color=teal,weight='bold')
    a,b,c,e = axes.flat
    for ax,title in zip(axes.flat,['10-year yield (%)','Last 60 outcomes and forecasts (bp)',
                                   'Mean absolute error (bp) by target year','Directional hit rate (%) by target year']):
        ax.set_title(title,loc='left',color=navy,weight='bold',pad=10)
        ax.grid(axis='y',alpha=.2)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0,labelsize=9)
    a.plot(o.index,o['10Y'],color=navy,lw=1.4)
    tail=z.tail(60)
    b.bar(tail['Target date'],tail.Actual,color='#9FADC1',label='Observed')
    b.plot(tail['Target date'],tail.Forecast,color=teal,label='Forecast',lw=2)
    b.legend(frameon=False,ncol=2,fontsize=8,loc='upper left')
    b.set_ylim(top=max(1,tail.Actual.max()*1.45))
    for axis,dates in [(a,o.index),(b,tail['Target date'].values)]:
        ticks = pd.DatetimeIndex(dates)[np.linspace(0,len(dates)-1,5).astype(int)]
        axis.set_xticks(ticks,ticks.strftime('%b %y' if axis==a else '%d %b'))
    years=stats.iloc[1:]
    x=np.arange(len(years))
    for key,offset,color in [('MAE',-.19,teal),('Flat MAE',.19,navy)]:
        bars=c.bar(x+offset,years[key],width=.38,color=color,label='Model' if offset<0 else 'No change')
        c.bar_label(bars,fmt='%.3f',fontsize=9,padding=2)
    c.set_ylim(0,max(.01,years[['MAE','Flat MAE']].max().max()*1.35))
    c.legend(frameon=False,ncol=2,fontsize=9)
    bars=e.bar(x,100*years['Hit rate'],width=.52,color=teal)
    e.bar_label(bars,fmt='%.1f',padding=3)
    e.axhline(50,color=orange,ls='--',lw=1.3)
    e.set_ylim(0,100)
    for ax in (c,e):
        ax.set_xticks(x,years.index)
    fig.text(.06,.032,'Unchanged yields and neutral signals excluded from direction only. Dashed line = 50%. The last forecast awaits an outcome.',color=navy)
    fig.savefig('forecast.png',dpi=150)
    plt.close(fig)
    with pd.ExcelWriter('Treasury_Review.xlsx',engine='xlsxwriter',datetime_format='yyyy-mm-dd') as writer:
        for name,frame in [('Evaluation',stats),('Forecasts',o)]:
            frame.to_excel(writer,sheet_name=name)
            sheet=writer.sheets[name]
            sheet.freeze_panes(1,1)
            sheet.set_column(0,0,18)
            for j,col in enumerate(frame.columns,1):
                fmt='0.00%' if col=='Hit rate' else '0.0000'
                sheet.set_column(j,j,max(16,len(col)+3),writer.book.add_format({'num_format':fmt}))
            if name=='Evaluation':
                row=len(frame)+3
                sheet.write(row,0,label)
                sheet.write(row+1,0,'Errors in basis points. Flat = no change. Forecasts are indexed by decision date. Price pct is in percentage points.')
                sheet.insert_image(row+3,0,'forecast.png',{'x_scale':.5,'y_scale':.5})
    o.to_csv('forecasts.csv')


if __name__=='__main__':
    path=sys.argv[1] if len(sys.argv)>1 else None
    data,cache=inputs(path)
    out=model(data)
    validate(data,out,cache)
    report(out,'WORKBOOK DEMO' if cache is not None else 'LOCAL CSV' if path else 'SYNTHETIC DEMO')
