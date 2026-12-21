"""Local broker dictionary. Never interpret an unknown word as an order."""
import re

# Only whole roots with known broker affixes. Descriptions may veto a match,
# but cannot introduce a contract that has an unrelated ticker.
FAMILIES={
 'NAS':('USD','NAS100 USTEC US100 NASDAQ100 NDX100 NQ100 USA100','納指 纳指 納斯達克100 纳斯达克100 納斯達克 纳斯达克 美科指'),
 'DOW':('USD','US30 DJ30 DJI30 DJIA DOW30 WS30 USA30 WALLSTREET30','道指 道瓊 道琼 道瓊斯 道琼斯 道瓊工業指數'),
 'SP':('USD','US500 SP500 SPX500 SPX USA500','標普 標普500 标普 标普500'),
 'HSI':('HKD','HK50 HK33 HSI HKG33 HSI50','恒指 恆指 恒生 恒生指數 恆生指數 恒生指数'),
 'DAX':('EUR','DE40 GER40 DAX40 DAX','德指 德國40 德国40'),
 'NIK':('JPY','JP225 JPN225 NIKKEI225','日經 日經225 日经 日经225'),
 'WTI':('USD','USOIL WTI XTIUSD WTIUSD WTI.OIL WTI.CMD USCRUDE WTI.CASH','美油 美國原油 美国原油 美原油 西德州原油'),
 'BRENT':('USD','UKOIL BRENT XBRUSD BRNUSD BRENTUSD UKBRENT BRN','布油 布倫特 布倫特原油 布伦特 布伦特原油 英油'),
}
CURRENCIES={'美元':'USD','美金':'USD','歐元':'EUR','欧元':'EUR','英鎊':'GBP','英镑':'GBP',
 '日圓':'JPY','日圆':'JPY','日元':'JPY','日幣':'JPY','澳元':'AUD','澳幣':'AUD','紐元':'NZD',
 '加元':'CAD','加幣':'CAD','瑞郎':'CHF','瑞士法郎':'CHF','港元':'HKD','港幣':'HKD','離岸人民幣':'CNH'}
ALIASES={word:code for code,(_,_,words) in FAMILIES.items() for word in words.split()}
ALIASES.update({'原油':'OIL','石油':'OIL','油價':'OIL','油价':'OIL','金價':'XAUUSD','金价':'XAUUSD',
                '黃金':'XAUUSD','黄金':'XAUUSD','白銀':'XAGUSD','白银':'XAGUSD',
                '比特幣':'BTCUSD','比特币':'BTCUSD'})
for left,base in CURRENCIES.items():
    for right,quote in CURRENCIES.items():
        if base!=quote:
            for sep in ('兌','兑','對','对'):
                ALIASES[left+sep+right]=base+quote
FX_SHORT={'歐美':'EURUSD','欧美':'EURUSD','鎊美':'GBPUSD','镑美':'GBPUSD','美日':'USDJPY',
          '澳美':'AUDUSD','紐美':'NZDUSD','美加':'USDCAD','美瑞':'USDCHF','歐日':'EURJPY',
          '鎊日':'GBPJPY','歐鎊':'EURGBP'}
ALIASES.update(FX_SHORT)
ROOTS={root:family for family,(_,roots,_) in FAMILIES.items() for root in roots.split()}
AFFIX=re.compile(r'^(?:(?:M|STD|PRO|ECN|RAW|CFD|CASH|SPOT|MINI|MICRO)[._+#-]|M)?('+'|'.join(re.escape(r) for r in sorted(ROOTS,key=len,reverse=True))+
                 r')(?:[._+#-]?(?:CASH|SPOT|PRO|STD|MINI|MICRO|M|R|I|ECN|RAW|CFD)|[.#_+-])?$')
BLOCK=re.compile(r'FUTUR|OPTION|PERPETUAL|INVERSE|LEVERAGED|SHORT ETF|EQUITIES|STOCKS?|(?:^|[^A-Z])(?:ETF|ETN|2X|3X)(?:[^A-Z]|$)|期貨|期权|期權|期货')
DESCRIPTION_HINTS={key:re.compile(pattern) for key,pattern in {
    'WTI':r'\bWTI\b|WEST TEXAS', 'BRENT':r'\bBRENT\b', 'NAS':r'NASDAQ[ -]?100',
    'DOW':r'DOW JONES|WALL STREET 30','HSI':r'HANG SENG','NIK':r'NIKKEI',
    'SP':r'S&P[ -]?500','DAX':r'\bDAX\b'}.items()}

def family(name):
    m=AFFIX.fullmatch(name.upper())
    return ROOTS[m[1]] if m else None

def classify(i):
    code=family(i.name)
    if not code or getattr(i,'expiration_time',0) or getattr(i,'trade_calc_mode',None) not in (0,2,3,4,5):
        return None
    meta=' '.join(str(getattr(i,k,'')) for k in ('description','path','category')).upper()
    if BLOCK.search(meta) or str(getattr(i,'currency_profit','')).upper()!=FAMILIES[code][0]:
        return None
    if any(other!=code and pattern.search(meta) for other,pattern in DESCRIPTION_HINTS.items()):
        return None
    return code

def parse_alias(text):
    """Only exact known names. An optional selection must be a broker ticker."""
    word,sep,symbol=text.partition('=')
    if word not in ALIASES and word not in CURRENCIES:
        return None
    if sep and (word in CURRENCIES or not re.fullmatch(r'[A-Za-z0-9._+#-]{1,40}',symbol)):
        return None
    return word,symbol

def candidates(hits,word,reason=None):
    names=sorted((i.name for i in hits),key=str.casefold)
    if not names:
        message='搵唔到合適合約，請核對 MT5 完整代號。'
    elif word in CURRENCIES:
        message='請講完整貨幣對及方向。買入貨幣對是買前者、賣後者。'
    elif word in ALIASES:
        message='請指定「'+word+'=完整代號」。只揀合約唔會執行之前嘅指令。'
    else:
        message='請揀完整券商代號，例如 ='+names[0]+'。'
    return dict(status='AMBIGUOUS' if names else 'NOT_FOUND',names=names[:20],count=len(names),
                submitted=False,message=reason or message)
