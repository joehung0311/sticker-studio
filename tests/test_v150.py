"""v1.5.0：產品成熟度打磨（首頁說明、手機截斷、詞庫密度、預設值、收藏用量、底部遮擋）"""
import sys, io
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:8765/'
R = []
def check(n, ok, d=''):
    R.append((n, bool(ok))); print(('PASS ' if ok else 'FAIL ') + n + (' — ' + str(d)[:220] if d != '' else ''))
def img():
    im = Image.new('RGBA', (640, 480), (255, 255, 255, 255)); ImageDraw.Draw(im).ellipse((120, 100, 520, 380), fill=(240, 120, 90, 255)); b = io.BytesIO(); im.save(b, 'PNG'); return b.getvalue()
SEED = """if(!sessionStorage.getItem('seeded')){sessionStorage.setItem('seeded','1');localStorage.clear();localStorage.setItem('ss_welcomed','true');indexedDB.deleteDatabase('sticker-studio');indexedDB.deleteDatabase('sticker-studio-editor');indexedDB.deleteDatabase('sticker-studio-pack');}"""
# 找出：超出畫面的元素、選單文字被截、placeholder 被截
CUT = r"""() => {
 const out=[]; const vw=document.documentElement.clientWidth; const cv=document.createElement('canvas').getContext('2d');
 const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'};
 const nm=e=>e.id?('#'+e.id):(typeof e.className==='string'&&e.className?'.'+e.className.split(' ')[0]:e.tagName);
 document.querySelectorAll('#view *').forEach(e=>{ if(!vis(e))return; const r=e.getBoundingClientRect(); let p=e.parentElement,sp=false;
   while(p&&p!==document.body){const o=getComputedStyle(p).overflowX; if(o==='auto'||o==='scroll'||o==='hidden'){sp=true;break} p=p.parentElement}
   if(!sp&&(r.right>vw+1||r.left<-1)) out.push('outside '+nm(e)); });
 document.querySelectorAll('#view select').forEach(s=>{ if(!vis(s))return; const cs=getComputedStyle(s); cv.font=cs.fontWeight+' '+cs.fontSize+' '+cs.fontFamily;
   const t=s.options[s.selectedIndex]?.text||''; if(cv.measureText(t).width>s.clientWidth-parseFloat(cs.paddingLeft)-parseFloat(cs.paddingRight)-18+1) out.push('select '+nm(s)+' '+t); });
 document.querySelectorAll('#view input[placeholder]').forEach(s=>{ if(!vis(s)||s.value)return; const cs=getComputedStyle(s); cv.font=cs.fontWeight+' '+cs.fontSize+' '+cs.fontFamily;
   if(cv.measureText(s.placeholder).width>s.clientWidth-parseFloat(cs.paddingLeft)-parseFloat(cs.paddingRight)+1) out.push('placeholder '+nm(s)); });
 if(document.documentElement.scrollWidth>vw+1) out.push('page-hscroll'); return out; }"""
COVER = """(sel)=>{const e=document.querySelector(sel); e.scrollIntoView({block:'center'}); const r=e.getBoundingClientRect(); const h=document.elementFromPoint(r.x+r.width/2, r.y+r.height/2); return !!h && (h===e || e.contains(h));}"""

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    for (W, H) in [(360, 740), (390, 844), (412, 915)]:
        P = f'[{W}] '
        ctx = b.new_context(viewport={'width': W, 'height': H}, is_mobile=True, has_touch=True)
        ctx.add_init_script(SEED); pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        cuts = []
        def scan(label):
            cuts.extend(label + ': ' + x for x in pg.evaluate(CUT))
        # ---- 1. 首頁說明 ----
        pg.goto(BASE + '#home'); pg.wait_for_selector('.what-is')
        wi = pg.inner_text('.what-is')
        check(P + '1. 首頁說明「這裡不直接生圖」與外部 AI 流程', '不直接生圖' in wi and 'ChatGPT' in wi and 'Gemini' in wi and '提示詞' in wi)
        r = pg.evaluate("document.querySelector('.what-is').getBoundingClientRect().bottom")
        check(P + '1. 說明在第一屏就看得到（不用捲動）', r < H - 62, r)
        scan('home')
        # ---- 2. 步驟列與表單不截斷 ----
        pg.goto(BASE + '#make'); pg.wait_for_selector('.stepper')
        fit = pg.evaluate("[...document.querySelectorAll('.stepper button')].every(b=>{const r=b.getBoundingClientRect();return r.left>=0&&r.right<=document.documentElement.clientWidth&&b.scrollWidth<=b.clientWidth+1})")
        check(P + '2. 六個步驟按鈕全部完整顯示在畫面內', fit)
        for typ in ['char', 'photo', 'text']:
            pg.evaluate(f"document.querySelector('input[name=mktype][value={typ}]').click()"); pg.wait_for_timeout(200)
            if typ == 'char': check(P + '1. STEP 1 說明圖片要到外部 AI 產生', '外部 AI' in pg.inner_text('#mk-flownote'))
            if typ == 'text': check(P + '1. 純文字類型說明不需要外部 AI', '不需要外部 AI' in pg.inner_text('#mk-flownote'))
            for s in range(1, 7):
                pg.evaluate(f"document.querySelector('.stepper [data-go=\"{s}\"]').click()"); pg.wait_for_timeout(250); scan(f'make-{typ}-{s}')
        pg.goto(BASE + '#editor'); pg.wait_for_selector('#ed-file', state='attached')
        pg.set_input_files('#ed-file', files=[{'name': 'a.png', 'mimeType': 'image/png', 'buffer': img()}]); pg.wait_for_timeout(700)
        for t in pg.eval_on_selector_all('.scroll-tabs > .tab', 'els=>els.map(e=>e.dataset.tab)'):
            pg.click(f'.scroll-tabs > .tab[data-tab="{t}"]'); pg.wait_for_timeout(200); scan('editor-' + t)
        for h in ['#collection', '#pack', '#taigi']:
            pg.goto(BASE + h); pg.wait_for_timeout(700); scan(h)
        check(P + '2. 全站下拉選單、輸入框提示、版面都沒有被截斷', not cuts, cuts[:6])
        # ---- 3. 詞庫密度 ----
        pg.goto(BASE + '#make'); pg.wait_for_selector('.stepper')
        pg.evaluate("document.querySelector('input[name=mktype][value=char]').click()"); pg.evaluate("document.querySelector('.stepper [data-go=\"3\"]').click()")
        pg.wait_for_selector('#mk-picker .tg-item'); pg.wait_for_timeout(200)
        info = pg.evaluate("""(()=>{const l=document.querySelector('#mk-picker .pp-list').getBoundingClientRect(); const it=[...document.querySelectorAll('#mk-picker .tg-item')];
          const vis=it.filter(e=>{const r=e.getBoundingClientRect();return r.top>=l.top-1&&r.bottom<=l.bottom+1}).length;
          const h=it[0].getBoundingClientRect().height; const s=it[0].querySelector('.star').getBoundingClientRect(), c=it[0].getBoundingClientRect();
          return {vis, h, starIn: s.right<=c.right+1&&s.top>=c.top-1, cols: new Set(it.slice(0,6).map(e=>Math.round(e.getBoundingClientRect().left))).size}})()""")
        check(P + '3. 詞庫卡片精簡：雙欄、單卡高度 < 60px', info['cols'] == 2 and info['h'] < 60, info)
        check(P + '3. 詞庫清單一次可看到 8 張以上卡片', info['vis'] >= 8, info)
        check(P + '3. 收藏星號仍在卡片內可點', info['starIn'])
        pg.evaluate("document.querySelector('#mk-lang').value='taigi'; document.querySelector('#mk-lang').dispatchEvent(new Event('change',{bubbles:true}))")
        pg.wait_for_selector('#mk-picker .tg-item .tl'); pg.wait_for_timeout(200)
        tg = pg.inner_text('#mk-picker .tg-item')
        check(P + '3. 台語卡片仍顯示正字／華語／臺羅與查核層級', ('華語' in tg or '意思' in tg) and pg.locator('#mk-picker .tg-item .tl').count() > 0 and pg.locator('#mk-picker .tg-item .tg-foot').count() > 0, tg[:80])
        pg.evaluate("document.querySelector('#mk-lang').value='kinmen'; document.querySelector('#mk-lang').dispatchEvent(new Event('change',{bubbles:true}))")
        pg.wait_for_timeout(800)
        check(P + '3. 金門話詞庫照常載入', pg.locator('#mk-picker .tg-item').count() > 20)
        # ---- 4. 預設 AI 不畫字 ----
        ctx2 = b.new_context(viewport={'width': W, 'height': H}, is_mobile=True, has_touch=True); ctx2.add_init_script(SEED)
        p2 = ctx2.new_page(); p2.goto(BASE + '#make'); p2.wait_for_selector('.stepper')
        p2.evaluate("document.querySelector('input[name=mktype][value=char]').click()"); p2.evaluate("document.querySelector('.stepper [data-go=\"3\"]').click()"); p2.wait_for_timeout(200)
        check(P + '4. 新使用者預設勾選「AI 不畫字，之後由 App 加」', p2.is_checked('input[name=mkai][value="0"]') and p2.evaluate("SS.draft.get().aiText") is False)
        p2.evaluate("document.querySelector('.stepper [data-go=\"6\"]').click()"); p2.wait_for_timeout(300)
        pt = p2.input_value('#mk-prompt')
        check(P + '4. 預設提示詞請 AI 不要畫字、預留位置', ('不畫字' in pt) or ('不要' in pt and '預留' in pt), pt[pt.find('文字'):][:80])
        ctx2.close()
        ctx.close()

    # ---- 4b. 既有草稿不被升級覆蓋：新預設只用在新建草稿 ----
    def legacy(draft_json):
        c = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        c.add_init_script("if(!sessionStorage.getItem('seeded')){sessionStorage.setItem('seeded','1');localStorage.clear();localStorage.setItem('ss_welcomed','true');localStorage.setItem('ss_draft',JSON.stringify(" + draft_json + "));}")
        g = c.new_page(); g.goto(BASE + '#make'); g.wait_for_selector('.stepper'); return c, g
    ctx, pg = legacy("{text:'舊草稿',aiText:true}")
    check('4. 既有草稿選「AI 直接畫字」：升級後保留，不被新預設覆蓋', pg.evaluate("SS.draft.get().aiText") is True and pg.evaluate("SS.draft.get().text") == '舊草稿')
    pg.evaluate("document.querySelector('input[name=mktype][value=char]').click()"); pg.evaluate("document.querySelector('.stepper [data-go=\"3\"]').click()"); pg.wait_for_timeout(150)
    check('4. 既有草稿的畫面選項也維持「讓 AI 直接畫字」', pg.is_checked('input[name=mkai][value="1"]'))
    pg.reload(); pg.wait_for_selector('.stepper'); pg.wait_for_timeout(300)
    check('4. 重新整理多次後仍保留原選擇', pg.evaluate("SS.draft.get().aiText") is True)
    ctx.close()
    ctx, pg = legacy("{text:'舊草稿',aiText:false}")
    check('4. 既有草稿選「App 加字」：照樣保留', pg.evaluate("SS.draft.get().aiText") is False)
    ctx.close()
    ctx, pg = legacy("{text:'很舊的草稿'}")
    check('4. 沒有記錄這個欄位的極舊草稿：沿用當時的舊預設，不改變', pg.evaluate("SS.draft.get().aiText") is True)
    ctx.close()

    # ---- 5. 收藏用量 ----
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True); ctx.add_init_script(SEED)
    pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    for h in ['#home', '#make', '#editor', '#pack']: pg.goto(BASE + h); pg.wait_for_timeout(600)
    pg.goto(BASE + '#collection'); pg.wait_for_function("document.querySelector('#co-usage').textContent.length>0"); pg.wait_for_timeout(500)
    u0 = pg.inner_text('#co-usage')
    check('5. 0 件作品時顯示「收藏 0 件作品，約 0 B」', '收藏 0 件作品，約 0 B' in u0, u0)
    check('5. 其餘用量清楚說明是 App 離線檔案，不是作品', '離線' in u0 and '不是你的作品' in u0, u0)
    pg.evaluate("(async()=>{const c=document.createElement('canvas');c.width=370;c.height=320;c.getContext('2d').fillRect(10,10,100,100);const b=await new Promise(r=>c.toBlob(r));window.__sz=b.size;await SS.saveSticker(b,'用量測試');})()"); pg.wait_for_timeout(500)
    pg.goto(BASE + '#home'); pg.goto(BASE + '#collection'); pg.wait_for_function("document.querySelector('#co-usage').textContent.includes('1 件')"); pg.wait_for_timeout(300)
    u1 = pg.inner_text('#co-usage'); sz = pg.evaluate("SS.idb.all().then(a=>SS.itemsBytes(a))")
    check('5. 存 1 張後，收藏大小 = 實際圖片大小', '收藏 1 件作品' in u1 and sz > 0 and pg.evaluate(f"SS.fmtBytes({sz})") in u1, (u1, sz))

    # ---- 6. 底部遮擋 ----
    pg.goto(BASE + '#make'); pg.wait_for_selector('.stepper')
    pg.evaluate("document.querySelector('input[name=mktype][value=text]').click()"); pg.wait_for_timeout(150)
    pg.evaluate("document.querySelector('.stepper [data-go=\"3\"]').click()"); pg.wait_for_timeout(150)
    check('6. STEP 1～5 的「下一步」仍固定在底部方便按', pg.evaluate("getComputedStyle(document.querySelector('.mk-nav')).position") == 'sticky')
    pg.evaluate("document.querySelector('.stepper [data-go=\"6\"]').click()"); pg.wait_for_selector('#mk-png'); pg.wait_for_timeout(400)
    check('6. 結果頁的步驟列不再浮在內容上', pg.evaluate("getComputedStyle(document.querySelector('.mk-nav')).position") == 'static')
    pg.evaluate("scrollTo(0,0)"); pg.wait_for_timeout(100)
    top = pg.evaluate("(()=>{const r=document.getElementById('mk-png').getBoundingClientRect();return [r.bottom, innerHeight - document.getElementById('bottom-nav').offsetHeight]})()")
    check('6. 純文字結果：「下載 PNG」不用捲動就在第一屏', top[0] <= top[1], top)
    for sel in ['#mk-png', '#mk-save', '#mk-pack1']:
        check(f'6. {sel} 沒有被底部列遮住', pg.evaluate(COVER, sel))
    pg.evaluate("document.querySelector('input[name=mktype][value=char]')||0"); pg.goto(BASE + '#make'); pg.wait_for_selector('.stepper')
    pg.evaluate("document.querySelector('.stepper [data-go=\"1\"]').click()"); pg.evaluate("document.querySelector('input[name=mktype][value=char]').click()"); pg.evaluate("document.querySelector('.stepper [data-go=\"6\"]').click()"); pg.wait_for_timeout(400)
    check('6. AI 結果頁：「複製提示詞」沒有被遮住', pg.evaluate(COVER, '#mk-result button'))
    pg.goto(BASE + '#taigi'); pg.wait_for_selector('#tg-list .tg-item'); pg.click('#tg-list .tg-item'); pg.wait_for_timeout(300)
    pg.evaluate("scrollTo(0, document.body.scrollHeight/3)"); pg.wait_for_timeout(200)
    sheet = pg.evaluate("(()=>{const s=document.getElementById('tg-sheet').getBoundingClientRect(), n=document.getElementById('bottom-nav').getBoundingClientRect(); return [s.bottom, n.top]})()")
    check('6. 台語專區選詞面板不會躲在底部導覽後面', sheet[0] <= sheet[1] + 1, sheet)
    # ---- 驗收後細修 ----
    pg.goto(BASE + '#collection'); pg.wait_for_selector('.coll-tabs')
    hs = pg.evaluate("[...document.querySelectorAll('.coll-tabs .tab')].map(t=>Math.round(t.getBoundingClientRect().height))")
    check('細修. 收藏分頁「常用文字」不換行，四個分頁高度一致', len(set(hs)) == 1 and hs[0] < 50, hs)
    pg.goto(BASE + '#editor'); pg.wait_for_selector('#ed-file', state='attached')
    pg.set_input_files('#ed-file', files=[{'name': 'a.png', 'mimeType': 'image/png', 'buffer': img()}]); pg.wait_for_timeout(700)
    c0 = pg.evaluate("document.querySelector('.scroll-tabs').className")
    check('細修. 加工室分頁列右側淡出，提示可往右滑（不像被切掉）', 'fade-r' in c0 and 'fade-l' not in c0, c0)
    pg.evaluate("(()=>{const s=document.querySelector('.scroll-tabs'); s.scrollLeft=s.scrollWidth})()"); pg.wait_for_timeout(200)
    c1 = pg.evaluate("document.querySelector('.scroll-tabs').className")
    check('細修. 滑到最右邊時改成左側淡出', 'fade-l' in c1 and 'fade-r' not in c1, c1)
    pg.goto(BASE + '#make'); pg.wait_for_selector('.stepper')
    pg.evaluate("document.querySelector('.stepper [data-go=\"1\"]').click()"); pg.evaluate("document.querySelector('input[name=mktype][value=char]').click()"); pg.evaluate("document.querySelector('.stepper [data-go=\"6\"]').click()"); pg.wait_for_timeout(400)
    note = pg.evaluate("document.getElementById('mk-tl').parentElement.textContent")
    check('細修. STEP 6 說明寫明是「文字語言」，不會被看成貼圖文字', '文字語言不變' in note and '繁體中文' in note, note)
    check('無 JavaScript 錯誤（手機）', not errs, errs[:3])
    ctx.close()

    # ---- 桌面版 ----
    ctx = b.new_context(viewport={'width': 1280, 'height': 800}); ctx.add_init_script(SEED)
    pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(BASE + '#home'); pg.wait_for_selector('.what-is')
    check('[桌面] 首頁說明顯示', pg.is_visible('.what-is'))
    pg.goto(BASE + '#make'); pg.wait_for_selector('.stepper')
    for s in range(1, 7): pg.evaluate(f"document.querySelector('.stepper [data-go=\"{s}\"]').click()"); pg.wait_for_timeout(200)
    check('[桌面] 結果欄與步驟並排、無截斷', pg.is_visible('#mk-result') and not pg.evaluate(CUT), pg.evaluate(CUT))
    pg.evaluate("document.querySelector('.stepper [data-go=\"3\"]').click()")
    pg.wait_for_timeout(300)
    cols = pg.evaluate("new Set([...document.querySelectorAll('#mk-picker .tg-item')].slice(0,8).map(e=>Math.round(e.getBoundingClientRect().left))).size")
    check('[桌面] 詞庫卡片至少 2 欄', cols >= 2, cols)
    check('無 JavaScript 錯誤（桌面）', not errs, errs[:3])
    ctx.close(); b.close()

ok = sum(1 for _, x in R if x); print(f'\n{ok}/{len(R)} 通過')
sys.exit(0 if ok == len(R) else 1)
