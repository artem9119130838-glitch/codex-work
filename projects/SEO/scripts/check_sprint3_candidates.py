# -*- coding: utf-8 -*-
import urllib.request, ssl, re, pandas as pd

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

# 1. Check main page for 'обход санкций'
html_main = urllib.request.urlopen(urllib.request.Request('https://longwang.ru/', headers={'User-Agent': 'Mozilla/5.0'}), context=ctx, timeout=15).read().decode('utf-8', errors='ignore')
sanctions_hits = re.findall(r'.{0,40}обход\s+санкц.{0,40}', html_main, re.I)
print("=== MAIN PAGE CHECK ===")
print("Hits for 'обход санкций':", len(sanctions_hits))
for h in sanctions_hits:
    print("  ->", h.strip())

# 2. Find top blog articles by GSC impressions excluding already updated ones
already_done = {
    'bayer-v-kitae-plyusy-i-minusy',
    'cargo-dostavka-iz-kitaya-v-rossiyu',
    'biznes-s-kitaem-s-nulya-chto-nuzhno-znat-nachinayushhemu-predprinimatelyu',
    'kupit-elektroniku-nesmotrya-na-sankczii',
    'kak-kupit-oborudovanie-kitay',
    'aviadostavka-gruzov-iz-kitaya',
    'payment-methods-china',
    'cheeper-shipping-china',
    'kak-nachat-biznes-s-kitaem-chast-1',
    'how-much-shipping-cost',
}

df = pd.read_csv('export_gwt_keywords.csv', sep=';', encoding='cp1251')
df['Impressions'] = pd.to_numeric(df['Impressions'], errors='coerce').fillna(0)
df['Clicks'] = pd.to_numeric(df['Clicks'], errors='coerce').fillna(0)

blog_df = df[df['URL'].str.contains('/useful-articles/', na=False)].copy()
agg = blog_df.groupby('URL').agg({'Impressions': 'sum', 'Clicks': 'sum'}).sort_values('Impressions', ascending=False).reset_index()

print("\n=== TOP BLOG CANDIDATES (not in Sprint 1-2) ===")
candidates = []
for _, r in agg.iterrows():
    slug = r['URL'].rstrip('/').split('/')[-1]
    if slug in already_done or slug == 'useful-articles':
        continue
    candidates.append((slug, r['URL'], int(r['Impressions']), int(r['Clicks'])))
    if len(candidates) >= 8:
        break

for slug, u, imp, clk in candidates:
    # Check live if b2b-callout is already there
    try:
        h = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), context=ctx, timeout=10).read().decode('utf-8', errors='ignore')
        has_callout = 'b2b-callout' in h
        has_calc = 'equipment-from-china' in h
        print(f"  {slug} | Impr={imp}, Clicks={clk} | callout={has_callout} | eq_link={has_calc}")
    except Exception as e:
        print(f"  {slug} | ERR: {e}")
