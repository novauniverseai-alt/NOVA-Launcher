const $=s=>document.querySelector(s), dialog=$('dialog'), rail=$('section'), toast=$('output')
let state,items=[],index=0,favorites=false,busy=false,timer,padName='',draft
let connectedPads=[]
const padHealth={waiting:'Нажмите кнопку или отклоните стик',live:'Ввод подтверждён',disabled:'Включите геймпад в F1',unmapped:'Назначьте кнопки',paused:'Пауза в Bridge',inactive:'Ввод направлен в другое окно',error:'Ошибка чтения',offline:'Геймпад не подключён'}
function controller(name,pads=[],failed=false){
 connectedPads=pads
 document.body.classList.toggle('padHints',pads.some(p=>p.slot===0))
 for(const key of document.querySelectorAll('footer kbd'))key.textContent=footerHint(key.dataset.action,key.dataset.base)
 if(padName&&padName!==name)error('Изменилось подключение геймпада')
 padName=name
 const health=pads.some(p=>p.health==='live')?'live':failed?'error':pads[0]?.health||'offline'
 $('#pad').dataset.health=health
 $('#pad').title=(name?name+' · ':'')+padHealth[health]
}
function error(msg){
 (dialog.open?dialog:document.body).append(toast)
 toast.textContent=msg;toast.hidden=false
 if(dialog.open)toast.scrollIntoView({block:'nearest'})
 clearTimeout(timer);timer=setTimeout(()=>toast.hidden=true,4800)
}
async function call(op,arg=null){
 if(busy)return
 busy=true
 try{
  const result=await request(op,arg)
  if(result?.error){error(result.error);return}
  return result
 }catch(e){error(String(e))}finally{busy=false}
}
function closeDialog(){
 if(dialog.open&&(dialog.querySelector('#exe')||dialog.querySelector('.studio'))&&typeof request==='function'){
  if(dialog.dataset.waiting)request('cancelForm',null)
  delete dialog.dataset.waiting
  request('discard',null)
 }
 dialog.oncancel=null;keyboardOff();dialog.close();toast.hidden=true;document.body.append(toast)
}
async function update(op,arg){
 let result=await call(op,arg)
 if(result?.androidPending)result=await waitAndroid(result)
 if(!result){
  if(op==='get')$('#loading16').hidden=true
  return
 }
 let key=result.saved||items[index]?.id
 if(op==='save'||op==='apkInstall'||op==='profile'||op==='import'){favorites=false;filter='';query=''}
 if(state&&op!=='profile'&&op!=='recover'&&result.player?.id===state.player.id){
  announceBadges(state,result)
 }
 if(op==='profile'){musicPlayer.pause();musicPlayer.removeAttribute('src');musicTitle='';index=0;key=result.selected}
 if(!state)key=result.selected
 state=result;closeDialog();render(key)
 $('#loading16').hidden=true
 if(result.androidNotice)error(result.androidNotice)
 if(op==='prefs')error('Настройки сохранены')
}
async function sessionEnded(warning){
 if(busy){setTimeout(()=>sessionEnded(warning),100);return}
 await refresh()
 if(warning)error(warning)
}
function refresh(){return update('get')}
function button(text,fn,cls=''){
 const b=document.createElement('button');b.textContent=text;b.className=cls;b.onclick=fn
 return b
}
function line(...children){
 const div=document.createElement('div');div.className='line';div.append(...children);dialog.append(div);return div
}
function show(title){
 closeDialog();dialog.className='';dialog.innerHTML='<h2></h2>';dialog.firstChild.textContent=title;dialog.showModal();dialog.scrollTop=0
}
if(artPack.horizon){
 document.documentElement.style.setProperty('--horizon','url("'+artPack.horizon+'")')
 document.body.classList.add('vista')
}
function render(key){
 const p=state.prefs
 Arcade.enrich(state)
 appearance(p)
 document.documentElement.style.setProperty('--accent',p.color)
 document.documentElement.style.setProperty('--speed',({normal:165,fast:95,off:0})[p.motion]+'ms')
 $('#all').classList.toggle('on',!favorites);$('#stars').classList.toggle('on',favorites)
 items=state.games.filter(g=>(!favorites||g.fav)&&matches(g))
 if(filter==='recent')items.sort((a,b)=>b.last-a.last)
 else if(p.sort==='manual'){const pos=g=>(state.order||[]).indexOf(g.id);items.sort((a,b)=>(pos(a)<0?1e6:pos(a))-(pos(b)<0?1e6:pos(b)))}
 else if(p.sort==='recent')items.sort((a,b)=>b.last-a.last)
 else if(p.sort==='name')items.sort((a,b)=>a.name.localeCompare(b.name,'ru'))
 else if(p.sort==='time')items.sort((a,b)=>b.seconds-a.seconds)
 document.body.classList.toggle('empty',!items.length)
 const oldTiles=new Map([...rail.children].map(el=>[el.dataset.key,el]))
 const batch=document.createDocumentFragment()
 for(const [i,g] of [...items,null].entries()){
  const tileKey=g?.id||'add',old=oldTiles.get(tileKey)
  const same=old&&old._game?.name===g?.name&&old._game?.image===g?.image&&old._game?.kind===g?.kind&&old._game?.fav===g?.fav
  const tile=same?old:button('',null,'tile'+(g?'':' add'))
  tile.dataset.key=tileKey;tile._game=g
  tile.setAttribute('aria-label',g?.name||'Добавить игру')
  tile.onclick=()=>{if(index===i)activate();else select(i)}
  tile.oncontextmenu=e=>{e.preventDefault();select(i);edit(g)}
  tile.classList.remove('active','missing')
  tile.classList.toggle('poster',!!(g?.builtin&&g.image===artPack[g.id]&&(!g.shape||g.shape==='original')&&(!g.zoom||g.zoom===100)))
  tile.classList.toggle('masked',!!(g?.image&&((g.shape&&g.shape!=='original')||(g.zoom&&g.zoom!==100))))
  if(same){
   if(g?.missing)tile.classList.add('missing')
   const pic=tile.querySelector('img')
   if(pic){coverStyle(pic,g);if(!pic.hasAttribute('src'))pic.src=g.image}
   batch.append(tile);continue
  }
  tile.style.setProperty('--delay',Math.min(i,7)*23+'ms')
  tile.classList.add('arrive')
  tile.addEventListener('animationend',()=>tile.classList.remove('arrive'),{once:true})
  if(g?.missing)tile.classList.add('missing')
  tile.tabIndex=-1;tile.title=g?.name||'Добавить игру'
  if(!g)tile.innerHTML='<b>＋</b>Добавить игру'
  else{
   const cover=document.createElement(g.image?'img':'b')
   if(g.image){coverStyle(cover,g);cover.decoding='async';cover.loading=i<9?'eager':'lazy';if(!state.current||!document.hidden)cover.src=g.image}
   else if(g.kind==='android'){cover.className='androidIcon';cover.append(icon('android'))}
   else if(g.kind==='web')cover.append(icon('globe'))
   else cover.textContent=Array.from(g.name)[0].toUpperCase()
   const caption=document.createElement('span')
   caption.textContent=g.name
   const hue=Array.from(g.name).reduce((a,c)=>a+c.codePointAt(0)*17,203)%360
   tile.style.setProperty('--hue',hue)
   tile.append(cover,caption)
   if(g.fav){let star=document.createElement('i');star.textContent='★';tile.append(star)}
  }
  batch.append(tile)
 }
 rail.textContent='';rail.append(batch)
 const found=items.findIndex(g=>g.id===key)
 select(found>=0?found:Math.min(index,items.length))
}
let lastMove=-Infinity,wheelFrame,wheelSteps=0,wheelRest=0,lastWheel=-Infinity
function select(i,instant=false){
 cancelAnimationFrame(wheelFrame);wheelFrame=0
 wheelSteps=0
 if(document.activeElement.tagName==='BUTTON')document.activeElement.blur()
 index=Math.min(items.length,Math.max(0,i))
 const tile=rail.children[index],grid=state.prefs.layout==='grid'
 const now=performance.now()
 const moving=!instant&&now-lastMove>125&&state.prefs.quality!=='eco'&&!state.current&&state.prefs.motion!=='off'&&!matchMedia('(prefers-reduced-motion:reduce)').matches
 lastMove=now
 // Measure once before writing selection styles. Keep visible neighbours in place.
 let x=0,y=0
 if(grid){
  const row=Math.floor(index/6),height=rail.clientHeight/2
  y=Math.min(row*height,Math.max(rail.scrollTop,(row-1)*height))
 }else{
  const left=tile.offsetLeft,width=tile.offsetWidth,gutter=rail.firstElementChild.offsetLeft
  x=Math.min(left-gutter,Math.max(rail.scrollLeft,left+width+gutter-rail.clientWidth))
 }
 scrollRail(Math.max(0,x),y,moving)
 rail.querySelector('.active')?.classList.remove('active')
 tile.classList.add('active')
 const g=items[index]
 $('h1').textContent=g?.name||''
 $('p').textContent=g?(state.current===g.id?'Игра запущена':g.last?'Готова к запуску':'Ещё не запускалась'):
 ''
 detail(g)
 hero(g)
 const heading=$('#info h1')
 heading.classList.toggle('long',!!g&&g.name.length>18)
 if(moving&&state.prefs.animated){
  heading.animate([{opacity:.55,transform:'translateY(4px)'},{opacity:1,transform:'none'}],{duration:155,easing:'ease-out'})
 }
 updateWebButton()

 const f=$('footer');f.textContent=''
 function hint(k,name,action){
  const b=button(name,()=>inputAction(action)),key=document.createElement('kbd');key.dataset.base=k;key.dataset.action=action;key.textContent=footerHint(action,k);b.prepend(key);f.append(b)
 }
 hint('−','Меню','menu');hint('+','Настройки','settings')
 if(g){hint('Y',g.fav?'Убрать звезду':'В избранное','favorite');hint('X','Изменить','edit')}
 hint(state.prefs.swap?'A':'B',(favorites||filter||query)?'Назад':'Питание','back')
 hint(state.prefs.swap?'B':'A',state.current?'К игре':g?(g.missing||g.review?'Изменить':g.kind==='web'||g.kind==='android'?'Открыть':'Играть'):noMatch()?'Все игры':'Добавить','ok')
}
function confirmAction(title,msg,label,action){
 show(title);const p=document.createElement('p');p.textContent=msg;dialog.append(p)
 line(button('Отмена',closeDialog),button(label,action,'danger')).firstChild.focus()
}
function quit(){powerMenu()}
function leave(){confirmAction('Выйти из NOVA?',state.current?'Игра останется открытой. Учёт времени остановится.':'Библиотека и настройки сохранены.','Выйти',()=>call('exit'))}
function gameMenu(){if(state?.current&&!dialog.open)activate()}
function activate(){
 if(state.current){
  const game=state.games.find(game=>game.id===state.current)
  session(game)
  const android=game?.kind==='android'
  const label=android?'Закрыть приложение':'Закрыть игру'
  const hint=android?'Сохраните прогресс. NOVA остановит приложение в LDPlayer.':'Сохраните прогресс перед выходом. Игра может запросить подтверждение.'
  line(button('Продолжить',()=>update('resume'),'primary'),button(label,()=>confirmAction(label+'?',hint,label,()=>update('close'))),button('Назад',closeDialog)).firstChild.focus()
  return
 }
 let g=items[index]
 if(!g)return noMatch()?browse():edit()
 if(g.builtin)return Arcade.start(g.id)
 if(g.review||g.missing)return edit(g)
 if(g.kind==='android'&&!state.android?.path)return androidHub()
 update('play',g.id)
}
function edit(g){
 if(g?.kind==='android')return androidEdit(g)
 if(g?.builtin)return gameDesign(g)
 show(g?.id?'Изменить игру':'Добавить игру')
 let obj={name:'',exe:'',folder:'',image:'',...g},fields={}
 const localOnly=[]
 const local=actionButton('Файл EXE',()=>switchKind(false),'screen')
 const site=actionButton('Сайт',()=>switchKind(true),'globe')
 local.id='fileSource';site.id='webSource'
 const switcher=line(local,site,actionButton('APK',androidHub,'android'));switcher.className='source-switch';switcher.hidden=!!g?.id
 const block=document.createElement('div')
 block.className='web-entry'
 const url=document.createElement('input')
 url.id='webAddress';url.inputMode='url';url.maxLength=4096
 url.value=g?.url||'';url.placeholder='https://example.org/game'
 const title=document.createElement('label');title.textContent='Адрес игры';title.htmlFor=url.id
 const status=document.createElement('label');status.id='webStatus'
 const open=actionButton('Ввести в браузере',async()=>{
  if(dialog.dataset.waiting){
   await call('cancelForm');delete dialog.dataset.waiting
   explain();return
  }
  if(await call('webForm')){dialog.dataset.waiting='1';explain()}
 },'globe')
 function explain(){
  open.lastChild.textContent=dialog.dataset.waiting?'Отменить ввод':'Ввести в браузере'
  status.textContent=dialog.dataset.waiting?'Форма открыта на этом компьютере. Передайте адрес в течение 5 минут.':
   'Сайт откроется внутри NOVA через iframe. Некоторые сайты запрещают встраивание.'
 }
 block.append(title,line(url),open,status);dialog.append(block)
 explain()
 for(const [key,label] of Object.entries({exe:'Исполняемый файл',name:'Название',folder:'Рабочая папка'})){
  let el=document.createElement('input');fields[key]=el;el.value=obj[key];el.placeholder=key==='exe'?'D:\\Games\\Game.exe':key==='folder'?'Папка файла .exe':'Название игры'
  if(key==='name')el.maxLength=80
  let l=document.createElement('label');l.textContent=label;l.htmlFor=el.id=key;dialog.append(l)
  const row=line(el)
  if(key!=='name')localOnly.push(l,row)
  if(key!=='name')row.append(button('Обзор',async()=>{
   let path=await call('pick',key)
   if(path){
    el.value=path
    if(key==='exe'){
     suggest()
     if(!obj.image&&!obj.blank)auto.click()
    }
   }
  }))
 }
 function suggest(){
  const path=fields.exe.value.split('"').join(''),pos=Math.max(path.lastIndexOf('\\'),path.lastIndexOf('/'))
  fields.folder.value=path.slice(0,pos+1)
  if(!fields.name.value)fields.name.value=path.slice(pos+1).replace(/\.exe$/i,'')
 }
 fields.exe.onchange=suggest
 const basic=[...dialog.children].slice(1)
 const auto=design(obj,'',fields.exe)
 const artwork=[...dialog.children].slice(1+basic.length)
 const windowPanel=document.createElement('details');windowPanel.innerHTML='<summary>Окно игры и масштаб</summary>';dialog.append(windowPanel)
 windowOptions(obj);windowPanel.append(dialog.querySelector('.windowOptions'))
 localOnly.push(auto,windowPanel)
 const more=document.createElement('details')
 more.open=!!g?.rom||!!g?.platform||!!g?.review
 more.innerHTML='<summary>Описание, фон и эмулятор</summary>'
 dialog.append(more)
 for(const [key,label] of Object.entries({category:'Коллекция',args:'Аргументы запуска',platform:'Платформа (например, PS1)',rom:'Файл игры для эмулятора'})){
  const el=document.createElement('input');el.placeholder=label;el.value=obj[key]||'';fields[key]=el
  const row=line(el);more.append(row)
  if(!['category','description'].includes(key))localOnly.push(row)
  if(key==='rom')row.append(button('Обзор',async()=>{let path=await call('pick','rom');if(path)el.value=path}))
 }
 function switchKind(web){
  keyboardOff()
  if(!web&&dialog.dataset.waiting){request('cancelForm',null);delete dialog.dataset.waiting;explain()}
  obj.kind=web?'web':undefined
  for(const el of localOnly)el.hidden=web
  block.hidden=!web
  site.classList.toggle('selected',web);local.classList.toggle('selected',!web)
  fields.name.placeholder=web?'Если пусто, используем домен':'Название игры'
  more.firstChild.textContent=web?'Коллекция':'Коллекция, аргументы и эмулятор'
  if(web)url.focus();else if(!switcher.hidden)local.focus()
 }
 function save(){
  if(dialog.dataset.waiting)return error('Сначала передайте ссылку или отмените ввод в браузере')
  for(const key in fields)obj[key]=fields[key].value
  if(obj.kind==='web')obj.url=url.value
  update('save',obj)
 }
 url.onkeydown=e=>{if(e.key==='Enter'){e.stopPropagation();fields.name.focus()}}
 switchKind(g?.kind==='web')
 if(g?.id&&g.kind!=='web')choice('Копии сохранений',()=>saves(g.id))
 const groups=[basic,artwork,[...dialog.children].slice(1+basic.length+artwork.length)]
 const panels=groups.map(children=>{
  const section=document.createElement('div')
  section.className='editorPage';section.append(...children);dialog.append(section);return section
 })
 function switchPanel(i){
  panels.forEach((el,k)=>{el.hidden=k!==i;strip.children[k].classList.toggle('selected',i===k)})
  keyboardOff();panels[i].scrollTop=0;dialog.scrollTop=0
 }
 dialog.className='editor'
 const strip=line(...['Игра','Оформление','Параметры'].map((label,i)=>button(label,()=>switchPanel(i))))
 strip.className='source-switch editorTabs';dialog.firstChild.after(strip)
 const close=button('×',closeDialog,'editorClose')
 close.title='Закрыть без сохранения';close.setAttribute('aria-label',close.title)
 dialog.firstChild.append(close)
 switchPanel(0)
 let row=line(button('Отмена',closeDialog),button('Сохранить',save,'primary'))
 if(g?.id)row.prepend(button('Удалить',()=>confirmAction('Убрать игру?','Файлы на диске сохранятся.','Убрать из библиотеки',()=>update('delete',g.id)),'danger'))
 row.className+=' stickyRow'
 if(!obj.kind)fields.exe.parentElement.querySelector('button').focus()
 else url.focus()
 dialog.scrollTop=0
}
function websiteDraft(data){
 if(!dialog.open||!dialog.dataset.waiting)return
 delete dialog.dataset.waiting
 keyboardOff()
 const status=$('#webStatus')
 status.previousElementSibling.lastChild.textContent='Ввести в браузере'
 if(!data){status.textContent='Время истекло. Можно открыть форму снова.';return}
 $('#webAddress').value=data.url
 if(!$('#name').value||data.name!==data.domain)$('#name').value=data.name
 status.textContent='Ссылка получена. Проверьте адрес перед сохранением.'
 $('#webAddress').focus()
}
function settings(){
 show('Настройки');dialog.className='preferences';draft={...state.prefs}
 function option(label,key,values){
  const list=Object.keys(values)
  const b=button('',()=>cycle(1))
  function cycle(dir){
   let value=list[(list.indexOf(String(draft[key]))+dir+list.length)%list.length]
   draft[key]=typeof draft[key]==='boolean'?value==='true':typeof draft[key]==='number'?+value:value
   b.textContent=values[value]
   if(key==='color')b.style.setProperty('--swatch',value)
  }
  cycle(0);b.cycle=cycle
  const name=document.createElement('span');name.textContent=label
  const row=line(name,b);row.dataset.pref=key
  b.setAttribute('aria-label',label)
 }
 const yn={true:'Вкл.',false:'Выкл.'}
 option('Полный экран','full',yn)
 option('Анимации','motion',{normal:'Плавные',fast:'Быстрые',off:'Отключены'})
 option('Цвет выделения','color',{'#aa93ff':'Лаванда','#68dafc':'Голубой','#7af0c0':'Мята','#ffacbe':'Розовый'})
 option('Сортировка','sort',{recent:'Недавние',name:'По названию',time:'По времени',none:'По добавлению',manual:'Вручную'})
 option('Геймпад','pad',yn)
 option('Подтверждение','swap',{false:'По модели',true:'Поменять местами'})
 option('Мёртвая зона стика','dead',{25:'25%',45:'45%',65:'65%'})
 option('Оформление','theme',{galaxy:'Galaxy',ocean:'Ocean',sunset:'Sunset',forest:'Forest',oled:'OLED',retro:'Retro'})
 option('Профиль графики','quality',{eco:'Экономичный',standard:'Стандартный',high:'Красивый'})
 option('Прокрутка и частицы · FPS','fps',{30:'30',60:'60'})
 option('Карточки','layout',{row:'Лента',grid:'Сетка'})
 option('Звуки меню','sound',yn)
 option('Управление NOVA Bridge','bridgePad',yn)
 option('Правый стик как мышь','cursor',yn)
 option('Полупрозрачное меню','overlay',yn)
 option('Заставка при запуске','boot',yn)
 option('Заставка при простое','idle',{0:'Нет',1:'1 мин',5:'5 мин',15:'15 мин'})
 option('Окно EXE','mode',modeNames)
 option('Размер EXE','scale',sizeNames)
 option('Игры магазина','arcadeMode',{inside:'Внутри NOVA',above:'Панель поверх'})
 option('Масштаб аркады','arcadeScale',{70:'70%',85:'85%',100:'100%'})
 option('Windows 7 · оставить панель задач','compat',yn)
 const groups=[['Экран',[0,1,2,3,7,10,21]],['Система',[8,9,11,14,15,16]],['Геймпад',[4,5,6,12,13]],['Запуск',[17,18,19,20]]]
 const rows=[...dialog.querySelectorAll('.line')]
 const tabs=line();tabs.className='tabs';dialog.firstChild.after(tabs)
 const launchNote=document.createElement('label')
 const overrides=state.games.filter(g=>!g.builtin&&!g.kind&&(g.mode&&g.mode!=='inherit'||g.size&&g.size!=='inherit'))
 launchNote.textContent='Для встраивания нужен оконный режим игры. Возврат — Ctrl + Shift + F10.'
 const reset=button('',()=>{draft.applyWindowToAll=!draft.applyWindowToAll;resetText()})
 function resetText(){reset.textContent=draft.applyWindowToAll?'✓ При сохранении применить режим и размер ко всем EXE':'Свой режим или размер у '+overrides.length+' игр · Применить общий ко всем'}
 resetText();reset.className='wide';dialog.append(reset)
 dialog.append(launchNote)
 const content=document.createElement('div');content.className='prefBody'
 content.append(...rows,reset,launchNote);dialog.append(content)
 const note=document.createElement('label')
 note.textContent=(padName||'Геймпад не подключён')+' · Для возврата удерживайте Select и Start (− и +) одну секунду.'
 content.append(note)
 function group(k){
  content.scrollTop=0
  note.hidden=k!==2
  launchNote.hidden=k!==3;reset.hidden=k!==3||!overrides.length
  rows.forEach((row,i)=>row.hidden=!groups[k][1].includes(i))
  ;[...tabs.children].forEach((t,i)=>t.classList.toggle('chosen',i===k))
 }
 groups.forEach(([title],i)=>tabs.append(actionButton(title,()=>group(i),['screen','settings','pad','play'][i])))
 group(0)
 const actions=line(button('Отмена',closeDialog),button('Сохранить',()=>update('prefs',draft),'primary'))
 actions.classList.add('fixedActions')
 dialog.oncancel=e=>{e.preventDefault();actions.lastChild.click()}
 tabs.firstChild.focus()
}
function tab(v){filter='';query='';favorites=v;index=0;render()}
function inputAction(a){
 if(busy&&dialog.open&&$('#apkCancel')){
  if(a==='back'||a==='ok')$('#apkCancel').click()
  return
 }
 if(Arcade.input(a))return
 if(!state||busy)return
 if(wake())return
 sound(a)
 if(keysPanel)return keyAction(a)
 if(dialog.open){
  const active=document.activeElement
  if(a==='back'){
   if(dialog.matches('.preferences,.extras16'))return dialog.querySelector('button.primary').click()
   return closeDialog()
  }
  const editorTabs=dialog.querySelector('.editorTabs')
  if(editorTabs&&(['prev','next'].includes(a)||editorTabs.contains(active)&&['left','right'].includes(a))){
   const list=[...editorTabs.children],n=list.findIndex(b=>b.classList.contains('selected'))
   const dest=list[(n+(['prev','left'].includes(a)?-1:1)+list.length)%list.length]
   dest.click();dest.focus();return
  }
  const tabs=dialog.querySelector('.tabs')
  if(tabs&&(['prev','next'].includes(a)||(tabs.contains(active)&&['left','right'].includes(a)))){
   const choices=[...tabs.children],pos=choices.findIndex(b=>b.classList.contains('chosen'))
   const dest=choices[(pos+(['prev','left'].includes(a)?-1:1)+choices.length)%choices.length]
   dest.click();dest.focus();return
  }
  if(tabs&&tabs.contains(active)&&a==='down'){
   dialog.querySelector('.prefBody .line:not([hidden]) button').focus();return
  }
  if(tabs&&a==='up'&&active===dialog.querySelector('.prefBody .line:not([hidden]) button')){
   tabs.querySelector('.chosen').focus();return
  }
  if(a==='ok'&&active===dialog)return dialog.querySelector('input,button')?.focus()
  if(a==='ok')return active.tagName==='INPUT'?keyboard(active):active.click()
  if(!['left','right','up','down'].includes(a))return
  if(dialog.classList.contains('dashboard')&&['up','down'].includes(a)){
   const cells=[...dialog.querySelectorAll('input,button')].filter(el=>el.offsetWidth)
   const rows=[...new Set(cells.map(el=>el.offsetTop))].sort((x,y)=>x-y)
   const y=rows[(rows.indexOf(active.offsetTop)+(a==='up'?-1:1)+rows.length)%rows.length]
   const distance=el=>Math.abs(el.offsetLeft+el.offsetWidth/2-active.offsetLeft-active.offsetWidth/2)
   cells.filter(el=>el.offsetTop===y).sort((x,y)=>distance(x)-distance(y))[0].focus()
   return
  }
  const delta=['left','up'].includes(a)?-1:1
  if(active.cycle&&['left','right'].includes(a))return active.cycle(delta)
  let els=[...dialog.querySelectorAll('input,button,summary')].filter(el=>el.offsetWidth)
  els[(els.indexOf(active)+delta+els.length)%els.length].focus();return
 }
 const currentFocus=document.activeElement
 const header=$('header')
 if(header.contains(currentFocus)&&['ok','back','up','down','left','right'].includes(a)){
  if(a==='ok'){currentFocus.blur();return currentFocus.click()}
  if(['up','down','back'].includes(a)){currentFocus.blur();return}
  const nav=[...header.querySelectorAll('button')].filter(b=>b.offsetWidth)
  nav[(nav.indexOf(currentFocus)+(a==='left'?-1:1)+nav.length)%nav.length].focus()
  return
 }
 if(a==='up'&&items.length&&(state.prefs.layout!=='grid'||index<6)){
  $('nav .on').focus();return
 }
 if(a==='back'&&!items.length&&$('#shortcuts .pointed'))a='up'
 if(!items.length&&['left','right','up','down','ok'].includes(a)&&!state.current){
  const options=[...document.querySelectorAll('#hero button,#shortcuts button')],pos=options.findIndex(b=>b.classList.contains('pointed'))
  if(a==='ok')return options[Math.max(pos,0)]?.click()
  const cols=$('#hero').children.length
  if(a==='up'&&pos<cols){$('nav .on').focus();return}
  const next=a==='down'?Math.min(options.length-1,pos<cols?cols+pos:pos):a==='up'?Math.min(cols-1,pos-cols):(pos+(a==='left'?-1:1)+options.length)%options.length
  options.forEach((b,i)=>b.classList.toggle('pointed',i===next))
  const candidate=options[next]._preview
  const title=$('h1')
  title.textContent=candidate?.name||title.dataset.initial
  $('#info p').textContent=candidate?Arcade.description(candidate.id):$('#info p').dataset.initial
  $('#info small').textContent=candidate?candidate.genre+'   /   Бесплатно':$('#info small').dataset.initial
  showWall(candidate)
  if(document.activeElement.tagName==='BUTTON')document.activeElement.blur()
  const hint=$('footer button:last-child')
  hint.lastChild.textContent=candidate?'В магазин':next?'Выбрать':noMatch()?'Все игры':'Добавить'
  return
 }
 const g=items[index]
 if(state.current&&a==='ok')return activate()
 if((a==='left'&&index>0)||(a==='right'&&index<items.length))select(index+(a==='left'?-1:1))
 if(a==='prev'||a==='next')tab(!favorites)
 if(a==='ok')activate()
 if(a==='settings')settings()
 if(a==='menu')menu()
 if(a==='random')randomGame()
 if(a==='shot')call('shot')
 if(a==='up'||a==='down'){
  if(state.prefs.layout==='grid'&&(a==='down'||index>=6))select(index+(a==='up'?-6:6))
  else menu()
 }
 if(a==='back')(favorites||query||filter)?tab(false):quit()
 if(a==='edit')edit(g)
 if(a==='favorite'&&g)update('fav',g.id)
}
document.onkeydown=e=>{
 if(busy&&dialog.open&&$('#apkCancel')){
  e.preventDefault()
  if(['Escape','Enter'].includes(e.key)&&!e.repeat)$('#apkCancel').click()
  return
 }
 if(Arcade.keys(e))return
 if(e.key==='Delete'&&!dialog.open&&items[index]){e.preventDefault();removeGame(items[index]);return}
 if(e.key==='F7'){e.preventDefault();if(!dialog.open&&state)services();return}
 if(e.key==='F6'){e.preventDefault();if(!dialog.open)openBrowser();return}
 if(e.key==='F5'){e.preventDefault();if(!dialog.open)Arcade.shop();return}
 if(wake()){e.preventDefault();return}
 if(keysPanel&&e.key==='Enter'){e.preventDefault();keyAction('ok');return}
 if(e.ctrlKey&&e.code==='KeyR'){e.preventDefault();return}
 if(e.ctrlKey&&e.code==='KeyF'&&!dialog.open&&state){e.preventDefault();quickSearch();return}
 if(e.ctrlKey||e.altKey||e.metaKey)return
 if(dialog.open&&e.target.tagName==='INPUT'&&['ArrowLeft','ArrowRight','x','y','s',' '].includes(e.key))return
 if(e.key==='Enter'&&e.target.tagName==='BUTTON'&&!rail.contains(e.target))return
 if(e.target.tagName==='SUMMARY'&&e.key==='Enter')return
 if(!dialog.open&&items.length&&!busy&&['Home','End'].includes(e.key)){
  e.preventDefault();select(e.key==='Home'?0:items.length-1,true);return
 }
 const action=({ArrowLeft:'left',ArrowRight:'right',ArrowUp:'up',ArrowDown:'down',Escape:'back',Enter:'ok',F4:'menu',F2:'edit',F3:'favorite',F1:'settings',PageUp:'prev',PageDown:'next'})[e.key]
 if(action){e.preventDefault();if(!e.repeat||['left','right','down','up'].includes(action))inputAction(action)}
}
rail.onwheel=e=>{
 if(!state||busy||dialog.open||!items.length||browsing||e.ctrlKey)return
 e.preventDefault()
 if(wake())return
 const horizontal=Math.abs(e.deltaX)>Math.abs(e.deltaY)
 const delta=horizontal?e.deltaX:e.deltaY
 if(!delta)return
 const now=performance.now()
 if(now-lastWheel>160||wheelRest*delta<0)wheelRest=0
 lastWheel=now
 const pixels=delta*(e.deltaMode===1?32:e.deltaMode===2?480:1)
 let steps
 if(Math.abs(pixels)>=48){steps=Math.sign(pixels)*Math.max(1,Math.round(Math.abs(pixels)/100));wheelRest=0}
 else{wheelRest+=pixels;steps=Math.trunc(wheelRest/36);wheelRest-=steps*36}
 if(!steps)return
 wheelSteps+=steps*(state.prefs.layout==='grid'&&!horizontal?6:1)
 if(wheelFrame)return
 wheelFrame=requestAnimationFrame(()=>{
  wheelFrame=0
  const dest=Math.max(0,Math.min(items.length,index+wheelSteps))
  wheelSteps=0
  if(dest!==index&&!dialog.open&&!busy&&!browsing)select(dest,true)
 })
}
$('#settings').onclick=settings;$('#quit').onclick=quit;$('#all').onclick=()=>tab(false);$('#stars').onclick=()=>tab(true)
let browsing=false
function browserVisible(value){
 browsing=value
 if(value){stopParticles();$('#movie').pause()}
 else{wake();if(state)appearance(state.prefs)}
}
async function openBrowser(address=''){
 if(await call('browser',address))closeDialog()
}
$('#miniBrowser').onclick=()=>openBrowser()
$('#pad').onclick=controls
$('#gs').onclick=()=>services()
function services(selected='steam'){
 if(!state||busy)return
 if(state.safe||state.current)return error('Откройте GS из библиотеки в обычном режиме')
 show('GS · Программы')
 dialog.className='services'
 const back=button('Назад',closeDialog)
 dialog.firstChild.append(back)
 async function change(slot,op){
  const paths=await call(op,slot)
  if(paths){state.gs=paths;services(slot)}
 }
 function row(slot,name,subtitle,glyph,open){
  const item=document.createElement('div')
  item.className='service '+slot
  const main=button('',open)
  const copy=document.createElement('span'),title=document.createElement('b'),detail=document.createElement('span')
  title.textContent=name;detail.textContent=subtitle;detail.title=subtitle
  copy.append(title,detail);main.append(icon(glyph),copy)
  const arrow=icon('arrow');main.append(arrow)
  item.append(main)
  if(state.gs?.[slot]){
   item.append(button('Изменить',()=>change(slot,'gsPick')),button('Отвязать',()=>change(slot,'gsClear')))
  }
  dialog.append(item)
  if(selected===slot)main.focus()
 }
 for(const [slot,name,glyph] of [['steam','Steam','pad'],['torrent','Торрент','download']]){
  const path=state.gs?.[slot]
  row(slot,name,path||'Выбрать EXE или ярлык Windows',glyph,async()=>{
   if(!path)return change(slot,'gsPick')
   if(await call('gsLaunch',slot))closeDialog()
  })
 }
 row('virustotal','VirusTotal','Поиск по ссылке или хешу · iframe','shield',()=>openBrowser('https://www.virustotal.com/gui/home/search'))
 note('Пути сохраняются в профиле. «Отвязать» убирает ссылку, программа остаётся на компьютере.')
}



for(const event of ['dragover','drop'])window.addEventListener(event,e=>e.preventDefault())
let filter='',query='',keysPanel=null,rememberTimer,first=true,activity=Date.now(),audioCtx,frame=0

const duration=n=>n<60?Math.floor(n)+' с':(n>=3600?Math.floor(n/3600)+' ч ':'')+Math.floor(n%3600/60)+' мин'+(n<3600?' '+Math.floor(n%60)+' с':'')
function note(text){
 const el=document.createElement('p');el.textContent=text;dialog.append(el);return el
}
function choice(text,fn,cls=''){
 const b=button(text,fn,cls);b.classList.add('wide');dialog.append(b);return b
}
function matches(g){
 if(query&&!([g.name,g.description,g.category,g.platform,g.domain].join(' ').toLowerCase().includes(query.toLowerCase())))return false
 if(filter==='recent')return !!g.last
 if(filter==='web')return g.kind==='web'
 if(filter==='rom')return !!g.rom||g.kind==='android'
 if(filter==='missing')return g.missing
 return !filter||filter==='cat:'+g.category||filter==='sys:'+g.platform
}
function browse(f='',q=''){
 filter=f;query=q;favorites=false;index=0;closeDialog();render()
}
function randomGame(){
 const list=items.filter(g=>!g.missing)
 if(!list.length)return error('Нет доступных игр')
 closeDialog();select(items.indexOf(list[Math.floor(Math.random()*list.length)]))
}
function menu(){
 show('Меню NOVA');dialog.className='dashboard'
 const input=document.createElement('input');input.placeholder='Найти игру';input.value=query
 const search=()=>browse('',input.value.trim())
 input.onkeydown=e=>{if(e.key==='Enter'){e.stopPropagation();search()}}
 line(input,button('Найти',search,'primary'),button('Браузер',()=>openBrowser()),button('GS',()=>services()))
 const actions=[['Магазин',()=>Arcade.shop()],['Добавить сайт',()=>edit({kind:'web'})],['Добавить игру',()=>edit()],['Сканировать папку',scan],['Коллекции',collections],['Случайная игра',randomGame],['Эмуляторы',emulators],['История и награды',stats],['Профили',profiles],['Геймпады',controls],['Система',system],['Перенос игр',transfer],['Оформление и запуск',extras],['Обслуживание',health],['Настройки',settings],['Питание',powerMenu]]
 const symbols=['bag','globe','add','folder','stack','shuffle','pad','chart','user','controls','screen','transfer','stack','screen','settings','power']
 for(let i=0;i<actions.length;i+=2)line(...actions.slice(i,i+2).map(([t,f],j)=>actionButton(t,f,symbols[i+j],'wide')))
 choice('Назад',closeDialog)
 input.focus()
}
$('#brand').onclick=profiles;$('#hub').onclick=menu
function collections(){
 show('Коллекции')
 choice('Все игры',()=>browse()).focus()
 choice('Недавно запускались',()=>browse('recent'))
 choice('Веб-игры',()=>browse('web'))
 choice('Потерянные файлы',()=>browse('missing'))
 for(const c of new Set(state.games.map(g=>g.category).filter(Boolean)))choice(c,()=>browse('cat:'+c))
 note('Чтобы создать коллекцию, впишите её название в карточку игры.')
 choice('Назад',menu)
}
function androidHub(){
 if(state.safe||state.current)return error('Откройте Android в обычном режиме и закройте активную игру')
 show('Android · APK')
 dialog.className='androidHub'
 const config=state.android||{}
 const apps=state.games.filter(g=>g.kind==='android')
 const banner=document.createElement('div')
 banner.className='androidBanner'
 const heading=document.createElement('div')
 const sub=document.createElement('small')
 sub.textContent='ЭМУЛЯТОР   /   ANDROID'
 const title=document.createElement('b')
 title.textContent='LDPlayer'
 heading.append(sub,title);banner.append(icon('android'),heading);dialog.append(banner)
 const install=async()=>{
  if(!state.android?.path)return configure()
  const apk=await call('apkPick')
  if(apk)androidPreview(apk)
 }
 const configure=async()=>{
  const config=await call('apkEngine')
  if(config){state.android=config;androidHub()}
 }
 note(config.path||'Установите совместимую с вашей Windows версию LDPlayer. Выберите ldconsole.exe или dnconsole.exe из его папки.')
 const setup=button(config.path?'Сменить консоль':'Выбрать консоль',configure,config.path?'':'primary')
 setup.id='apkEngine'
 const index=button('Экземпляр №'+(config.index||0),()=>{
  show('Экземпляр LDPlayer')
  note('Введите индекс из диспетчера LDPlayer. Первый экземпляр обычно имеет номер 0. Все карточки Android этого профиля открываются в выбранном экземпляре.')
  const field=document.createElement('input')
  field.value=config.index||0;field.inputMode='numeric';field.maxLength=3
  line(field)
  line(button('Назад',androidHub),button('Сохранить',async()=>{
   const current=await call('apkIndex',field.value)
   if(current){state.android=current;androidHub()}
  },'primary'))
  field.focus()
 })
 line(setup,index)
 note('Включите локальный ADB в настройках LDPlayer. Для возврата в NOVA нажмите Ctrl + Shift + F10.')
 const add=actionButton('Выбрать APK',install,'add','primary')
 add.id='apkPick';add.hidden=!config.path
 line(button('Назад',emulators),...(apps.length?[button('Мои приложения · '+apps.length,()=>browse('sys:Android'))]:[]),add)
 ;(config.path?add:setup).focus()
}
function androidPreview(apk){
 show('Добавить приложение')
 dialog.className='androidHub'
 const name=document.createElement('input')
 name.value=apk.name;name.maxLength=80;name.placeholder='Название приложения'
 name.setAttribute('aria-label','Название приложения')
 line(name)
 note(apk.package+'\n'+apk.file).className='apkDetails'
 note('Установка в LDPlayer №'+(state.android.index||0)+'. Используйте APK из доверенных источников. Если приложение уже есть, NOVA подключит установленную версию.')
 const ok=button('Установить и добавить',()=>update('apkInstall',{name:name.value,package:apk.package}),'primary')
 ok.id='apkInstall'
 line(button('Назад',androidHub),ok).firstChild.focus()
}
function androidEdit(g){
 show('Приложение Android')
 dialog.className='androidHub'
 const name=document.createElement('input')
 name.value=g.name;name.maxLength=80;name.setAttribute('aria-label','Название приложения')
 note('LDPlayer №'+(state.android?.index||0)+'   ·   '+g.package)
 line(name)
 const obj={...g}
 design(obj,'')
 line(button('Удалить',()=>removeGame(g),'danger'),button('Назад',closeDialog),
      button('Сохранить',()=>update('save',{...obj,name:name.value}),'primary'))
 name.focus()
}
async function waitAndroid(result){
 show('Android · LDPlayer')
 dialog.className='androidHub'
 const status=note(result.message)
 const cancel=choice('Прекратить ожидание',()=>{
  cancel.disabled=true
  cancel.textContent='Прекращаем ожидание…'
 })
 cancel.id='apkCancel';cancel.focus()
 dialog.oncancel=e=>{e.preventDefault();cancel.click()}
 busy=true
 try{
  while(result.androidPending){
   await new Promise(resolve=>setTimeout(resolve,450))
   result=await request(cancel.disabled?'apkCancel':'apkPoll',null)
   if(result.androidPending)status.textContent=cancel.disabled?'Уже начатая установка в Android может продолжиться.':result.message
  }
 }catch(e){result={error:String(e)}}finally{busy=false}
 if(result.error){
  show('Android · LDPlayer');note(result.error)
  choice('Настроить Android',androidHub)
  choice('К библиотеке',closeDialog,'primary').focus()
  return
 }
 return result
}
function emulators(){
 show('Эмуляторы');dialog.className='systems'
 note('Укажите EXE установленного эмулятора и выберите файл игры в дополнительных полях. NOVA передаст путь после аргументов.')
 choice('Добавить',()=>edit({platform:'NES'}),'primary').focus()
 choice('Android · Установить APK',androidHub).id='androidHub'
 choice('Импортировать каталог и обложки',romImport)
 choice('Встроенный CHIP-8 · открыть в магазине',()=>Arcade.shop('chip8'))
 choice('Все платформы',()=>browse('rom'))
 for(const c of new Set(['NES','SNES','Mega Drive','PS1','PS2','PSP','Game Boy Advance','Nintendo 64',...state.games.map(g=>g.platform).filter(Boolean)])){
  const n=state.games.filter(g=>g.platform===c).length
  choice(c+'   ·   '+n,()=>n?browse('sys:'+c):edit({platform:c}))
 }
 choice('Назад',menu)
}
async function scan(){
 if(!await call('scan'))return
 show('Поиск программ')
 note('Ищу до 250 программ в пяти уровнях подпапок…')
 const cancel=choice('Назад',menu)
 const poll=async()=>{
  if(!cancel.isConnected||!dialog.open)return
  const paths=await call('results')
  if(!paths)return setTimeout(poll,300)
  show('Найдено программ · '+paths.length)
  note('Выберите программу, чтобы проверить и добавить её.')
  choice('Назад',menu).focus()
  for(const path of paths)choice(path,()=>edit({exe:path,name:path.split(/[\\/]/).pop().slice(0,-4)}))
 }
 setTimeout(poll,300)
}
function transfer(){
 show('Перенос игр')
 note('Экспорт включает адреса сайтов, пути и аргументы. Для импорта локальных игр нужны доступные файлы.')
 choice('Экспортировать',async()=>{if(await call('export'))error('Библиотека сохранена')}).focus()
 choice('Импортировать',()=>confirmAction('Добавить карточки?','Используйте только доверенные файлы. Проверьте адреса и команды в карточках.','Выбрать JSON',()=>update('import')))
 choice('Назад',menu)
}
function profiles(){portrait()}
function switchPlayer(){
 show('Кто играет?')
 const p=state.player
 choice(p.avatar+'   '+p.name+'   ✓',closeDialog,'primary').focus()
 for(const other of state.profiles)choice(other.avatar+'   '+other.name,()=>update('profile',{id:other.id}))
 choice('Новый профиль',()=>player(false))
 choice('Фото профиля',()=>update('themeFile','photo'))
 choice('Изменить текущий',()=>player(true))
}
function player(rename){
 show(rename?'Изменить профиль':'Новый профиль')
 let name=document.createElement('input');name.maxLength=24;name.placeholder='Имя игрока';name.value=rename?state.player.name:''
 const icons=['✦','☾','♜','♞','◆','☀','♥']
 let avatar=rename?state.player.avatar:icons[0]
 const b=button(avatar,()=>{avatar=icons[(icons.indexOf(avatar)+1)%icons.length];b.textContent=avatar})
 line(b,name);name.focus()
 if(!rename)note('Карточки копируются. Время, история и избранное начинаются с нуля.')
 line(button('Назад',profiles),button('Сохранить',()=>update('profile',{name:name.value,avatar,rename}),'primary'))
}
function stats(){
 show('История и награды')
 const games=state.games.filter(g=>g.last||g.id===state.timer).map(g=>({...g,seconds:live(g)})).sort((a,b)=>b.last-a.last)
 note(state.player.name+'   ·   '+duration(games.reduce((s,g)=>s+g.seconds,0))+'   ·   Игр запущено '+games.length)
 const day=new Date(),date=[day.getFullYear(),String(day.getMonth()+1).padStart(2,'0'),String(day.getDate()).padStart(2,'0')].join('-'),days=state.days||{}
 const xp=Math.floor(games.reduce((n,g)=>n+g.seconds,0)/60)+games.reduce((sum,g)=>sum+(g.best||0),0)+(state.unlocked||[]).length*50
 note('Уровень '+(1+Math.floor(xp/500))+'  ·  '+xp+' XP   ·   Сегодня '+duration(days[date]||0)+'  ·  Месяц '+duration(Object.keys(days).filter(k=>k.startsWith(date.slice(0,7))).reduce((s,k)=>s+days[k],0)))
 note('Задание дня · 5 минут в играх   '+((days[date]||0)>=300?'✓   +5 ◆':duration(days[date]||0)+' / 5 мин'))
 note('Топ по времени  ·  '+games.slice().sort((a,b)=>b.seconds-a.seconds).slice(0,3).map(g=>g.name).join(' / '))
 const earned=state.unlocked||[]
 for(const [id,label,ok] of [['first','Первый запуск',games.length],['ten','Коллекционер · 10 игр',state.games.length>=10],['five','Исследователь · 5 игр',games.length>=5],['design','Дизайнер',state.designed],['pad','Консольщик',state.connected||padName]])line((ok||earned.includes(id)?'★   ':'☆   ')+label)
 choice('Назад',menu).focus()
 for(const g of games)note(g.name+' · '+duration(g.seconds)+' · '+(g.last?new Date(g.last*1000).toLocaleDateString('ru'):'Сейчас'))
}
function powerMenu(){
 show('Питание и выход')
 choice('Вернуться',closeDialog).focus()
 choice('Рабочий стол',()=>update('desktop'))
 choice('Закрыть NOVA',leave)
 choice(sleepTimer?'Отменить таймер сна':'Таймер сна',sleepOptions)
 for(const [mode,title] of [['sleep','Сон'],['restart','Перезагрузка'],['off','Выключение компьютера']])choice(title,()=>update('power',mode))
}
function session(g){
 show(g?.kind==='android'?'Приложение запущено':'Игра запущена')

 line(button('Звук −',()=>call('volume','down')),button('Без звука',()=>call('volume','mute')),button('Звук +',()=>call('volume','up')))
 line(button('Снимок экрана',()=>call('shot')),button('Нагрузка',system),button('Настройки',settings))
 if(g?.kind==='android'){note('Android · '+g.name+' · LDPlayer останется открытым после выхода из приложения.');return}
 if(!state.safe)choice('Встроить окно повторно',()=>update('embed'))
 if(g&&!state.safe)
  choice('Отделить окно игры',()=>update('detach'))
}
async function system(){
 show('Система')
 const report=note('Считываю показатели…')
 async function sample(){
  if(!dialog.open||!report.isConnected)return
  const r=await call('monitor')
  if(r)report.textContent=[r.cpu+' · '+r.cores+' потоков',r.gpu,'Процессор  '+(r.load==null?'…':r.load+'%'),r.ram?'Память  '+r.used+' / '+r.ram+' ГБ':'', 'Свободно  '+r.free+' ГБ'+(r.free<2?'  ·  Мало места':'')].filter(Boolean).join('\n')
  setTimeout(sample,1500)
 }
 if(state.timer&&!state.current)choice('Завершить веб-сеанс',()=>update('stopWeb'))
 choice('Автозапуск NOVA   ·   '+(state.autorun?'Вкл.':'Выкл.'),()=>confirmAction('Автозапуск',state.autorun?'Убрать NOVA из автозагрузки?':'Открывать NOVA при входе в Windows для текущего пользователя?',state.autorun?'Отключить':'Включить',()=>update('startup',!state.autorun)))
 choice('Снимок экрана через 1,2 с',()=>call('shot'))
 choice('Галерея и музыка',()=>media())
 choice('Пульт телефона',()=>phone())
 choice('Назад',state.current?activate:menu).focus()
 sample()
}

const bindings={'':'Стандарт',ok:'Выбрать',back:'Назад',favorite:'Избранное',edit:'Изменить',menu:'Меню',settings:'Настройки',prev:'Предыдущая',next:'Следующая',random:'Случайная',up:'Вверх',down:'Вниз',left:'Влево',right:'Вправо',click:'Клик',shot:'Снимок'}
const layouts={
 switch:['B','A','Y','X','−','HOME','+','L3','R3','L','R'],
 xbox:['A','B','X','Y','View','Xbox','Menu','LS','RS','LB','RB'],
 ps:['×','○','□','△','Share','PS','Options','L3','R3','L1','R1'],
 generic:['1','2','3','4','Select','Home','Start','L3','R3','L','R']
}
const layoutNames={switch:'Nintendo',xbox:'Xbox',ps:'PlayStation',generic:'USB / DirectInput'}
function padLabels(p){
 const type=p?.layout||'switch'
 const triggers=type==='switch'?['ZL','ZR']:type==='xbox'?['LT','RT']:['L2','R2']
 return [...layouts[type],'↑','↓','←','→','Снимок','P1','P2','P3','P4','Панель',...triggers]
}
function footerHint(action,fallback){
 const keys={menu:'F4',settings:'F1',favorite:'F3',edit:'F2',back:'Esc',ok:'Enter'}
 return connectedPads.some(p=>p.slot===0)?padHint(action,fallback):keys[action]||fallback
}
function padHint(action,fallback){
 const p=connectedPads.find(p=>p.slot===0)
 if(!p?.mapping)return fallback
 const k=p.mapping.indexOf(action)
 return k>=0?padLabels(p)[k]:'—'
}
function gameHelp(text){
 if(text.startsWith('A D W'))return text
 return text.replace(/\b[AX]\b/g,v=>padHint(v==='A'?'ok':'edit',v))
}
function devicePrefs(p,change){
 const devices={...state.prefs.devices}
 if(change)devices[p.model]={...devices[p.model],...change}
 else delete devices[p.model]
 return update('prefs',{...state.prefs,devices})
}
function drivers(initial='auto'){
 show('Драйвер Xbox 360')
 dialog.className='drivers'
 const card=document.createElement('div')
 card.className='busCard'
 const product=document.createElement('strong'),version=document.createElement('span')
 card.append(product,version);dialog.append(card)
 const description=note('Проверка версии…')
 description.setAttribute('role','status')
 const progress=document.createElement('progress')
 progress.hidden=true;progress.setAttribute('aria-label','Загрузка установщика')
 dialog.append(progress)
 const actions=document.createElement('div')
 actions.className='busActions'
 dialog.append(actions)
 const back=choice('Назад к геймпадам',controls)
 back.focus()
 let last='',seq=0
 function confirmDriver(action,label,message){
  show(label+'?')
  note(message)
  line(button('Отмена',()=>drivers('poll')),button(label,()=>drivers(action),action==='remove'||action==='clear'?'danger':'primary')).firstChild.focus()
 }
 async function run(action){
  const token=++seq
  let r
  try{r=await request('driver',action)}catch(e){r={error:String(e)}}
  if(seq!==token||!card.isConnected||!dialog.open)return
  if(!r||r.error){description.textContent=r?.error||'Не удалось получить состояние.';return}
  product.textContent='ViGEmBus   ·   '+r.version
  version.textContent=!r.supported?'Windows 7 SP1':r.installed?(r.installed==='?'?'Версия неизвестна':'Установлен '+r.installed):'Не установлен'
  version.classList.toggle('ready',!!r.installed&&!r.older)
  progress.hidden=r.phase!=='download'
  progress.max=r.size;progress.value=r.progress
  description.textContent=r.message+(progress.hidden?'':'   '+Math.floor(100*r.progress/r.size)+' %')
  const signature=JSON.stringify([r.waiting,r.phase,r.cached,r.stored,r.installed,r.older,r.direct])
  if(last!==signature){
   const restore=actions.contains(document.activeElement)||document.activeElement===back
   last=signature;actions.textContent=''
   function item(label,fn,cls=''){actions.append(button(label,fn,cls))}
   if(r.phase==='download')item('Отменить загрузку',()=>run('cancel'))
   if(!r.waiting&&r.supported){
    if(!r.installed&&!r.cached)item('Скачать · 14,1 МБ',()=>run('download'),'primary')
    if((!r.installed&&r.cached)||r.older){
     const verb=r.older?'Обновить':'Установить'
     item(verb+' ViGEmBus',()=>confirmDriver(r.older?'update':'install',verb+' ViGEmBus',
       'Версия '+r.version+' для Windows 7 SP1. Закройте игры и завершите Bridge в трее. NOVA проверит файл и подпись. Завершите установку в мастере Windows. Не используйте старый автообновлятор ViGEm.'),'primary')
    }
    item('Проверить версию',()=>run('check'))
    if(r.installed)item('Удалить драйвер',()=>confirmDriver('remove','Удалить драйвер',
     'ViGEmBus используется во всей системе. Виртуальные геймпады в других программах тоже могут перестать работать. Закройте игры и Bridge. '+(r.direct?'Windows запросит подтверждение.':'Откроется список программ Windows для удаления ViGEmBus.')),'danger')
    if(r.stored)item('Удалить установщик',()=>confirmDriver('clear','Удалить установщик',
     'Будет удалён только скачанный EXE. Автоматическая загрузка отключится. Установленный драйвер продолжит работать.'))
   }
   if(restore)(actions.firstChild||back).focus()
  }
  if(r.waiting)setTimeout(()=>{if(seq===token&&dialog.open&&card.isConnected)run('poll')},350)
 }
 run(initial)
}
function controls(){
 show('Геймпады')
 if(!state.safe)choice('Драйвер Xbox 360   ·   ViGEmBus  ›',()=>drivers())
 if(!state.safe)choice('NOVA Pad   ·   Мобильный геймпад  ›',async()=>{
  if(await call('mobilePad'))closeDialog()
 })
 const startBridge=choice('Запустить Bridge 3.0',()=>call('bridgeStart'))
 startBridge.hidden=true
 const report=note('Поиск устройств…')
 report.className='padStatus'
 choice('Переподключить геймпад',async()=>{
  if(await call('padReset'))error('Повторный поиск… Отпустите кнопки и стики.')
 })
 report.style.whiteSpace='pre-line'
 const map=document.createElement('div');map.className='padMap';dialog.append(map)
 const lights=[[78,65],[88,44],[68,44],[78,22],[37,23],[49,79],[57,23],[16,29],[63,76],[13,3],[87,3],[29,46],[29,86],[21,66],[37,66]]
 lights.forEach(([x,y])=>{const el=document.createElement('i');el.style.left=x+'%';el.style.top=y+'%';map.append(el)})
 const list=document.createElement('div');dialog.append(list)
 let signature='',activeId
 async function sample(){
  if(!report.isConnected||!dialog.open)return
  const {pads:r,error:failure,bridge}=await request('padStatus',null)
  startBridge.hidden=state.safe||bridge!=='off'
  const issue=failure||(bridge==='old'?'Открыта старая версия Bridge. Завершите её в трее и запустите NOVA+Bridge.cmd.':'')
  if(!report.isConnected||!dialog.open)return
  const key=JSON.stringify(r.map(p=>[p.instance,p.model,p.layout,p.slot]))
  if(signature!==key){
   signature=key;list.textContent=''
   for(const p of r){
    const title=(p.slot==null?'Настроить':('Игрок '+(p.slot+1)))+' · '+p.name+'  ›'
    list.append(button(title,()=>devicePanel(p),'wide'))
   }
  }
  const pressed=r.find(p=>p.keys.length||p.raw?.pressed.length||p.axes.some(v=>Math.abs(v)>8500))
  if(pressed)activeId=pressed.instance
  const current=r.find(p=>p.instance===activeId)||r[0],labels=padLabels(current)
  ;[...map.children].forEach((el,k)=>{
   el.textContent=labels[k];el.classList.toggle('lit',!!current?.keys.includes(k))
  })
  report.dataset.health=issue?'error':current?.health||'offline'
  report.textContent=(issue?issue+'\n':'')+(current?[current.source+' · '+padHealth[current.health],current.name+' · '+layoutNames[current.layout]+' · '+(['Разряжен','Низкий заряд','Средний заряд','Полный заряд','Провод'][current.battery]||'Заряд неизвестен'),
   current.slot==null?'Выберите «Настроить» и назначьте кнопки.':current.keys.map(k=>labels[k]).join(' ')+'   '+(current.raw?current.raw.pressed.join(' '):['Левый','Правый'].map((name,i)=>name+' '+current.axes.slice(2*i,2*i+2).map(v=>Math.round(v/327.67)+'%').join(' / ')).join('  ·  '))].join('\n'):'Подключите геймпад по USB или Bluetooth')
  setTimeout(sample,100)
 }
 const test=choice('Проверить кнопки · 10 секунд',()=>{
  if(report.dataset.testing)return
  report.dataset.testing='true'
  test.textContent='Проверка ввода… Управление меню приостановлено'
  setTimeout(()=>{delete report.dataset.testing;test.textContent='Проверить кнопки · 10 секунд'},10000)
 })
 dialog.querySelector('button').focus()
 line(button('Геймпад 1',()=>padPrefs(0)),button('Геймпад 2',()=>padPrefs(1)))
 choice('Общая раскладка',()=>remap())
 choice('Сбросить настройки всех геймпадов',()=>confirmAction('Сбросить настройки?','Будут сброшены все назначения, включая USB-геймпады этого профиля.','Сбросить',()=>update('prefs',{...state.prefs,buttons:{},center:[0,0],swap:false,slots:{},devices:{}})))
 choice('Назад',menu)
 sample()
}
function devicePanel(p){
 show(p.name)
 note('Настройки для этой модели в текущем профиле. Распознано как '+layoutNames[p.kind]+'.')
 if(p.raw)choice(p.slot==null?'Назначить кнопки':'Настроить USB заново',()=>learnPad(p),'primary')
 const types=Object.keys(layoutNames)
 let type=p.layout
 const b=button(layoutNames[type]+'  ›',()=>b.cycle(1))
 b.cycle=d=>{type=types[(types.indexOf(type)+d+types.length)%types.length];b.textContent=layoutNames[type]+'  ›'}
 line('Подписи и раскладка',b)
 choice('Применить раскладку',()=>devicePrefs(p,{layout:type}))
 if(p.slot!=null){
  choice('Назначения этой модели',()=>remap(p))
  if(!p.raw)choice('Калибровать левый стик',()=>confirmAction('Калибровка','Отпустите стик этого геймпада.','Запомнить центр',async()=>{
   const r=await call('pads'),current=r?.find(q=>q.instance===p.instance)
   if(current)devicePrefs(p,{center:current.axes.slice(0,2)})
   else error('Геймпад отключён')
  }))
  choice('Сбросить настройки модели',()=>confirmAction('Сбросить настройки модели?','Для USB без готовой раскладки снова потребуется назначить кнопки.','Сбросить',()=>devicePrefs(p,null)))
 }
 choice('Назад',controls)
 dialog.querySelector('button').focus()
}
function learnPad(p){
 show('Настройка USB')
 const info=note('Отпустите кнопки и стики. Нажмите «Начать» мышью или клавишей Enter.')
 info.dataset.testing='true'
 const tasks=[[0,'Подтверждение · нижняя кнопка'],[1,'Назад · правая кнопка'],[11,'Вверх'],[12,'Вниз'],[13,'Влево'],[14,'Вправо'],[4,'Меню · Select'],[6,'Настройки · Start'],[2,'Избранное · левая кнопка'],[3,'Изменить · верхняя кнопка'],[9,'L'],[10,'R'],[5,'Home'],[7,'Левый стик · нажатие'],[8,'Правый стик · нажатие'],[21,'Левый триггер'],[22,'Правый триггер']]
 let pos=0,neutral,waiting=true,raw=Array(23).fill('')
 const status=note('Для направления используйте крестовину или отклоните стик.')
 const begin=choice('Начать',async()=>{
  begin.disabled=true
  const q=(await request('pads',null)).find(q=>q.instance===p.instance)
  if(!q)return error('Геймпад отключён')
  neutral=q.raw.values;begin.hidden=true;draw();sample()
 },'primary')
 const skip=choice('Пропустить',()=>{pos++;draw()})
 const save=choice('Сохранить',()=>devicePrefs(p,{raw,neutral}),'primary')
 skip.hidden=save.hidden=true
 choice('Сначала',()=>learnPad(p))
 choice('Отмена',controls)
 begin.focus()
 function draw(){
  waiting=true
  info.textContent=pos===tasks.length?'Готово. Сохраните раскладку.':(pos+1)+' / '+tasks.length+'   ·   '+tasks[pos][1]
  skip.hidden=pos<6||pos===tasks.length
  save.hidden=pos!==tasks.length
  if(!save.hidden)save.focus()
 }
 async function sample(){
  if(!dialog.open||!info.isConnected||pos>=tasks.length)return
  const q=(await request('pads',null)).find(q=>q.instance===p.instance)
  if(!info.isConnected||pos>=tasks.length)return
  if(!q){status.textContent='Устройство отключено. Подключите его и заново откройте настройку.';return}
  const down=q.raw.pressed.slice()
  q.raw.values.forEach((v,i)=>{if(Math.abs(v-neutral[i])>17500)down.push('a'+i+(v>neutral[i]?'+':'-'))})
  if(!down.length){waiting=false;status.textContent='Нажмите и отпустите одну кнопку или отклоните стик.'}
  else if(!waiting&&down.length===1){
   waiting=true
   if(raw.includes(down[0]))status.textContent='Уже назначено. Отпустите кнопку и выберите другую.'
   else{raw[tasks[pos++][0]]=down[0];status.textContent='Отпустите кнопку или стик.';draw()}
  }
  setTimeout(sample,40)
 }
}
function remap(p){
 const labels=padLabels(p||connectedPads.find(q=>q.slot===0))
 show('Назначение кнопок')
 const map={...(p&&state.prefs.devices[p.model]?.buttons||state.prefs.buttons)},values=Object.keys(bindings)
 note((p?p.name:'Общие назначения по позиции кнопки')+' · Возврат в меню — '+labels[4]+' и '+labels[6])
 labels.forEach((label,i)=>{
  const b=button(bindings[map[i]||''],()=>b.cycle(1))
  b.cycle=d=>{
   let v=values[(values.indexOf(map[i]||'')+values.length+d)%values.length]
   if(v)map[i]=v;else delete map[i]
   b.textContent=bindings[v]
  }
  line(label,b)
 })
 line(button('Отмена',controls),button('Применить',()=>p?devicePrefs(p,{buttons:map}):update('prefs',{...state.prefs,buttons:map}),'primary'))
 dialog.querySelector('button').focus()
}
function padInput(a,i=0){
 if(i&&Arcade.duo()&&!['back','menu','settings'].includes(a))return Arcade.second(a)
 document.body.classList.toggle('padMode',!state?.prefs.cursor)
 if(!dialog.open||!dialog.querySelector('[data-testing]'))inputAction(a)
}
function keyboardOff(){
 if(keysPanel){keysPanel.remove();keysPanel=null}
}
function keyboard(el){
 keyboardOff()
 const panel=document.createElement('div');panel.className='keyboard';keysPanel=panel
 el.parentElement.after(panel)
 let page=el.inputMode==='numeric'?2:el.inputMode==='url'?1:0,upper=false
 const draw=()=>{
  panel.textContent=''
  let letters=['йцукенгшщзхъфывапролджэячсмитьбюё','qwertyuiopasdfghjklzxcvbnm','0123456789.,:;!?@#_+-=&%~/\\()"'][page]
  for(let key of [...(upper?letters.toUpperCase():letters),'␣','⌫','⇧','Я/A','✓']){
   panel.append(button(key,()=>{
    if(key==='✓'){keyboardOff();el.focus();el.dispatchEvent(new Event('change'));return}
    if(key==='Я/A'){page=(page+1)%3;draw();return}
    if(key==='⇧'){upper=!upper;draw();return}
    if(key==='⌫')el.value=el.value.slice(0,-1)
    else if(el.maxLength<0||el.value.length<el.maxLength)el.value+=key==='␣'?' ':key
    el.scrollLeft=el.scrollWidth;el.dispatchEvent(new Event('input'))
   }))
  }
  panel.firstChild.focus()
 }
 draw()
}
function keyAction(a){
 const all=[...keysPanel.children],i=all.indexOf(document.activeElement)
 if(a==='ok')all[i]?.click()
 else if(a==='back'){const el=keysPanel.previousElementSibling.querySelector('input');keyboardOff();el.focus()}
 else all[(i+({left:-1,right:1,up:-10,down:10}[a]||0)+all.length)%all.length].focus()
}
function wake(){
 activity=Date.now()
 if(!$('#splash').hidden){$('#splash').hidden=true;return true}
 return false
}
document.addEventListener('mousemove',()=>{document.body.classList.remove('padMode');wake()})
document.addEventListener('pointerdown',e=>{if(wake())e.preventDefault()},true)
document.addEventListener('click',e=>{if(e.target.closest('button'))sound('ok')})
function sound(a){
 if(!state?.prefs.sound||document.hidden)return
 try{
  if(!audioCtx)audioCtx=new AudioContext()
  if(audioCtx.state==='suspended')audioCtx.resume()
  const now=audioCtx.currentTime,osc=audioCtx.createOscillator(),gain=audioCtx.createGain()
  osc.frequency.value=a==='ok'?670:a==='back'?330:490
  osc.frequency.exponentialRampToValueAtTime(240,now+.065)
  gain.gain.setValueAtTime(.035,now);gain.gain.exponentialRampToValueAtTime(.0001,now+.08)
  osc.connect(gain);gain.connect(audioCtx.destination);osc.start();osc.stop(now+.085)
 }catch(e){}
}
function splash(){
 const el=$('#splash')
 el.hidden=false
 el.querySelector('span').textContent='Нажмите любую кнопку'
}
setInterval(()=>{
 if(!browsing&&!Arcade.active()&&state?.prefs.idle&&!document.hidden&&!dialog.open&&!state.current&&Date.now()-activity>state.prefs.idle*60000)splash()
},5000)
let retroReady=false
function appearance(p){
 if(!retroReady&&(!artPack.horizon||p.theme==='retro')){drawRetro();retroReady=true}
 document.body.style.fontSize='clamp('+14*p.uiSize/100+'px,'+1.32*p.uiSize/100+'vw,32px)'
 document.body.classList.toggle('animated',p.animated)
 const brand=$('#brand')
 brand.lastChild.textContent=state.brand||'NOVA'
 brand.querySelector('svg').style.display=state.logo?'none':''
 brand.style.backgroundImage=state.logo?'url('+state.logo+')':''
 brand.classList.toggle('customLogo',!!state.logo)
 $('#splash b').textContent=(state.logo?'':'✦ ')+(state.brand||'NOVA')
 $('#splash b').style.backgroundImage=brand.style.backgroundImage
 const movie=$('#movie')
 movie.hidden=browsing||!state.movie||state.current!=null||p.quality==='eco'||p.motion==='off'
 if(movie.hidden){movie.pause();movie.removeAttribute('src')}
 else request('movie',null).then(src=>{if(src&&!movie.hidden){movie.src=src;movie.muted=true;movie.play().catch(()=>{movie.hidden=true;error('Не удалось воспроизвести WebM')})}})
 document.body.dataset.theme=p.theme
 document.body.dataset.quality=p.quality
 document.body.classList.toggle('eco',p.quality==='eco'||p.motion==='off')
 document.body.classList.toggle('playing',!!state.current)
 rail.classList.toggle('grid',p.layout==='grid')
 const tools=$('#tools')
 tools.textContent=''
 const player=$('#player')
 player.textContent=state.player.name
 const avatar=document.createElement('b');avatar.textContent=state.player.avatar;player.prepend(avatar)
 if(state.photo){avatar.className='photo';avatar.style.backgroundImage='url('+state.photo+')'}
 player.onclick=profiles
 tools.append(actionButton('Коллекции',collections,'stack'))
 const grid=p.layout==='grid'
 tools.append(actionButton(grid?'Лента':'Сетка',()=>update('prefs',{...p,layout:grid?'row':'grid'}),grid?'row':'grid'))
 if(query||filter)tools.append(button((query||filter.split(':')[1]||({web:'Веб-игры',rom:'Эмуляторы',recent:'Недавние',missing:'Потерянные'})[filter])+'   ×',()=>browse(),'primary'))
 clearInterval(frame)
 const dust=$('#dust')
 dust.textContent=''
 if(!browsing&&p.quality==='high'&&p.motion!=='off'&&!state.current&&!matchMedia('(prefers-reduced-motion:reduce)').matches){
  for(let i=0;i<45;i++){
   const dot=document.createElement('i')
   dot.style.cssText='left:'+Math.random()*100+'%;top:'+Math.random()*100+'%;opacity:'+Math.random()
   dust.append(dot)
  }
  frame=setInterval(()=>{if(!document.hidden)dust.style.transform='translateY('+Math.sin(Date.now()/4200)*5+'vh)'},1000/p.fps)
 }
 if(first){
  first=false
  setTimeout(async()=>{let m=await request('monitor',null);if(m?.free<2)error('Мало места на диске · '+m.free+' ГБ')},1700)
 }
}
let wallTimer
function showWall(g){
 const wall=$('#wall'),custom=g?.wall||state.background
 const illustration=g?.builtin&&g.id!=='colony'&&artPack[g.id]
 const fallback=!g?.builtin&&state.prefs.quality==='high'&&g?.image
 const src=!state.current&&(g?.wall||(!$('#movie').hidden?'':state.background||
  (state.prefs.quality!=='eco'&&(illustration||fallback))))
 clearTimeout(wallTimer)
 if(wall._last===src)return
 function paint(){
  wall._last=src
  wall.classList.toggle('illustrated',!!src&&!custom)
  wall.classList.toggle('soft',!!src&&!custom&&!illustration)
  wall.style.backgroundImage=src?'url("'+src+'")':'none'
  wall.style.opacity=src?(!custom&&!illustration?'.46':'1'):'0'
 }
 if(!src||state.prefs.quality==='eco'||state.prefs.motion==='off')paint()
 else wallTimer=setTimeout(paint,70)
}
function detail(g){
 showWall(g)
 if(g){
  if(g.missing)$('p').textContent='Файл не найден · Измените путь через F2'
  else if(g.review)$('p').textContent='Проверьте команду запуска через F2'
  else if(g.description)$('p').textContent=g.description
 }
 clearTimeout(rememberTimer)
 if(g&&state.selected!==g.id&&!state.current)rememberTimer=setTimeout(()=>{
  if(!busy&&items[index]===g&&state.selected!==g.id){state.selected=g.id;request('remember',g.id)}
 },600)
}

document.addEventListener('visibilitychange',()=>{
 if(!state?.current)return
 for(const [i,tile] of [...rail.children].entries()){
  const img=tile.querySelector('img')
  if(!img)continue
  if(document.hidden)img.removeAttribute('src')
  else if(items[i]?.image)img.src=items[i].image
 }
})

let resizeFrame
window.addEventListener('resize',()=>{
 if(!items.length||!state||Arcade.active()||dialog.open)return
 cancelAnimationFrame(resizeFrame)
 resizeFrame=requestAnimationFrame(()=>{if(!dialog.open&&!Arcade.active()&&items.length)select(index,true)})
})
let scrollFrame
function scrollRail(x,y,moving){
 cancelAnimationFrame(scrollFrame)
 const left=rail.scrollLeft,top=rail.scrollTop
 const duration=state.prefs.motion==='fast'?45:75
 if(left===Math.max(x,0)&&top===y)return
 const start=performance.now(),step=1000/state.prefs.fps
 let last=-Infinity
 function draw(now){
  const t=Math.min(1,Math.max(0,(now-start)/duration))
  if(t===1||now-last>=step-1){
   const a=1-Math.pow(1-t,3)
   rail.scrollLeft=left+(x-left)*a
   rail.scrollTop=top+(y-top)*a
   last=now
  }
  if(t<1)scrollFrame=requestAnimationFrame(draw)
 }
 if(!moving){rail.scrollLeft=x;rail.scrollTop=y}
 else scrollFrame=requestAnimationFrame(draw)
}

const symbols={
 globe:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M2 12h20M12 2q-9 10 0 20 9-10 0-20Z',
 bag:'M4 8h16l1 13H3ZM8 10V7a4 4 0 0 1 8 0v3',
 add:'M12 4v16M4 12h16',
 folder:'M2 19V5h7l3 3h10v11H2Z M3 11h18',
 play:'M6 4l13 8-13 8Z',
 stack:'M12 3 2 8l10 5 10-5Z M2 12l10 5 10-5M2 16l10 5 10-5',
 shuffle:'M3 6h3c6 0 6 12 12 12h3m-3-3 3 3-3 3M3 18h3q3 0 4-3m4-6q2-3 4-3h3m-3-3 3 3-3 3',
 pad:'M8 6h8q4 0 5 6l1 6q-1 4-6-1H8q-5 5-6 1l1-6q1-6 5-6Z M6 12h4m-2-2v4m7-1h.2m2-2h.2',
 controls:'M4 6h7m4 0h5M4 12h3m4 0h9M4 18h9m4 0h3 M11 4h4v4h-4ZM7 10h4v4H7ZM13 16h4v4h-4Z',
 chart:'M4 20V10h4v10ZM10 20V4h4v16ZM16 20V7h4v13Z',
 user:'M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0M4 21q0-6 8-6t8 6',
 download:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
 shield:'M12 2l8 3v6q0 7-8 11-8-4-8-11V5ZM8 11l3 3 5-5',
 android:'M4 14a8 8 0 0 1 16 0H4Zm3-6L5 4m12 4 2-4M9 11h.1m5.9 0h.1M4 17h16l-2 3H6Z',
 screen:'M3 4h18v13H3ZM8 21h8m-4-4v4',
 transfer:'M6 4v16m-4-4 4 4 4-4m8 4V4m-4 4 4-4 4 4',
 settings:'M9 5l1-2h4l1 2 4 2 2 3-1 2 1 3-2 3-4 1-1 2h-4l-1-2-4-1-2-3 1-3-1-2 2-3ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
 power:'M12 2v10M7 5a9 9 0 1 0 10 0',
 grid:'M3 3h7v7H3Zm11 0h7v7h-7ZM3 14h7v7H3Zm11 0h7v7h-7Z',
 row:'M2 5h8v14H2Zm12 0h8v14h-8Z',
 search:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0M15 15l6 6',
 pencil:'M4 16 16 4l4 4-12 12H4ZM13 7l4 4',
 more:'M5 12h.01M12 12h.01M19 12h.01',
 star:'M12 2l3 6.5 7 .9-5 5 1 7-6-3-6 3 1-7-5-5 7-.9Z',
 arrow:'M4 12h16m-6-6 6 6-6 6'
}
function icon(id){
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
 svg.setAttribute('viewBox','0 0 24 24')
 svg.setAttribute('aria-hidden','true')
 const path=document.createElementNS(svg.namespaceURI,'path')
 path.setAttribute('d',symbols[id]);svg.append(path)
 return svg
}
function actionButton(title,fn,id,cls=''){
 const b=button(title,fn,cls);b.prepend(icon(id));return b
}
$('#miniBrowser').append(icon('globe'));$('#find').append(icon('search'));$('#find').onclick=quickSearch
function noMatch(){return !items.length&&!!(query||filter||favorites)}
function hero(g){
 const empty=!items.length,filtered=noMatch(),actions=$('#hero')
 const shortcuts=$('#shortcuts')
 actions.textContent='';shortcuts.textContent=''
 const title=$('h1')
 title.title=g?.name||''
 const shelf=$('#shelf span')
 document.body.classList.toggle('discover',empty&&!filtered)
 document.body.classList.toggle('filtered',filtered)
 shelf.textContent=empty?'Быстрый доступ':(favorites?'Избранное':'Мои игры')+'  ·  '+items.length
 if(!g){
  $('small').textContent=filtered?'Библиотека':empty?'':'Библиотека'
  title.textContent=filtered?(favorites?'Нет избранных игр':'Игры не найдены'):empty?'Добро пожаловать':'Новая игра'
  $('p').textContent=filtered?(favorites?'Нажмите Y на карточке игры, чтобы добавить её сюда.':'Сбросьте фильтр или попробуйте другой запрос.'):empty?'Добавьте игру с компьютера или по ссылке.':'Выберите файл EXE или укажите адрес сайта.'
 }else{
  const meta=$('#info small')
  meta.textContent=''
  meta.append(icon(g.kind==='web'?'globe':g.kind==='android'?'android':g.builtin?'pad':'screen'),[g.platform||(g.kind==='web'?'Веб':'ПК'),g.category,g.fav?'★ Избранное':''].filter(Boolean).join('   ·   '))
  if(g.kind==='web')$('p').textContent=g.review?'Проверьте ссылку через F2':g.domain+'   ·   '+(g.description||'Откроется внутри NOVA')
  else if(g.kind==='android')$('p').textContent=g.review?'Проверьте пакет через F2':g.description||'LDPlayer   ·   '+g.package
  else if(g.builtin)$('#info p').textContent=g.description||Arcade.description(g.id)
  else if(!g.missing&&!g.review&&g.last&&!g.description)$('p').textContent='Последний запуск '+new Date(g.last*1000).toLocaleDateString('ru')
 }
 if(g&&!g.builtin&&!g.kind&&!state.current&&!g.review&&!g.missing){
  const mode=g.mode&&g.mode!=='inherit'?g.mode:state.prefs.mode
  $('#info small').append('   ·   '+modeNames[mode])
 }
 const play=state.current?'К игре':filtered?'Все игры':g?(g.review||g.missing?'Изменить':g.kind==='web'?'Открыть сайт':g.kind==='android'?'Открыть':['universe','chip8'].includes(g.id)?'Открыть':'Играть'):'Добавить игру'
 const primary=actionButton(play,activate,state.current?'play':filtered?'row':g?(g.review||g.missing?'pencil':g.kind==='web'?'globe':'play'):'add','primary')
 if(empty)primary.classList.add('pointed')
 actions.append(primary)
 if(g){
  const fav=actionButton('',()=>update('fav',g.id),'star',g.fav?'marked':'')
  fav.title=g.fav?'Убрать из избранного':'В избранное';fav.setAttribute('aria-label',fav.title)
  const pencil=actionButton('',()=>edit(g),'pencil')
  pencil.title='Изменить игру';pencil.setAttribute('aria-label',pencil.title)
  const more=actionButton('',()=>gameActions(g),'more','moreActions')
  more.title='Действия с игрой';more.setAttribute('aria-label',more.title)
  actions.append(fav,pencil,more)
 }else actions.append(actionButton(filtered?'Поиск':'Поиск в папке',filtered?quickSearch:scan,filtered?'search':'folder'))
 if(empty){
  if(!filtered){
   $('#tools').textContent=''
   $('#tools').append(actionButton('Весь магазин',()=>Arcade.shop(),'arrow'))
   const site=actionButton('',()=>edit({kind:'web'}),'globe')
   site.title='Добавить сайт';site.setAttribute('aria-label',site.title);actions.append(site)
   shelf.textContent='Бесплатные игры'
   for(const id of ['spark3','drift','blocks','night','coil','colony']){
    const entry=state.catalog.find(g=>g.id===id&&g.price===0)
    if(!entry)continue
    const b=button('',()=>Arcade.shop(id),'suggestion')
    b._preview={...entry,builtin:true}
    const cover=new Image();cover.src=Arcade.art(id);cover.alt=''
    const text=document.createElement('span');text.textContent=entry.name
    b.append(cover,text)
    shortcuts.append(b)
   }
  }else{
   for(const [name,fn,id] of [['Магазин',()=>Arcade.shop(),'bag'],['Эмуляторы',emulators,'pad'],['Геймпады',controls,'controls'],['Статистика',stats,'chart']]){
    const b=actionButton(name,fn,id)
    b.append(icon('arrow'));shortcuts.append(b)
   }
  }
  for(const node of [title,$('#info p'),$('#info small')])node.dataset.initial=node.textContent
 }
}
function gameActions(g){
 show(g.name)
 choice('Изменить игру',()=>edit(g)).focus()
 choice(g.fav?'Убрать из избранного':'Добавить в избранное',()=>update('fav',g.id))
 if(g.kind==='android')choice('Настроить Android',androidHub)
 if(!g.builtin&&!g.kind)choice('Копии сохранений',()=>saves(g.id))
 choice('Удалить из библиотеки',()=>removeGame(g),'danger')
 choice('Назад',closeDialog)
}
function quickSearch(){
 show('Поиск игр')
 const input=document.createElement('input')
 input.placeholder='Название, платформа или коллекция';input.value=query
 const submit=()=>browse('',input.value.trim())
 line(input,button('Найти',submit,'primary'))
 const results=document.createElement('div')
 dialog.append(results)
 function suggest(){
  const term=input.value.trim().toLowerCase()
  results.textContent=''
  const list=state.games.filter(g=>[g.name,g.category,g.platform,g.domain].join(' ').toLowerCase().includes(term))
  if(!list.length)results.textContent=state.games.length?'Совпадений нет':'В библиотеке пока нет игр'
  for(const g of list.slice(0,8)){
   results.append(actionButton(g.name,()=>{closeDialog();favorites=false;filter='';query='';render(g.id)},'search','wide result'))
  }
 }
 input.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();e.stopPropagation();submit()}}
 input.oninput=suggest;suggest();input.focus()
 choice('Назад',closeDialog)
}
function stopParticles(){clearInterval(frame)}

const modeNames={classic:'Свернуть NOVA',above:'Поверх NOVA',inside:'Внутри NOVA'}
const sizeNames={native:'Исходный',auto:'Автоувеличение',double:'Увеличить ×2',triple:'Увеличить ×3',fit:'Вписать в экран',integer:'Целый множитель'}
function windowOptions(obj){
 const area=document.createElement('div');area.className='windowOptions'
 const heading=document.createElement('b');heading.textContent='Окно игры'
 area.append(heading);dialog.append(area)
 const sizes={inherit:'По умолчанию',...sizeNames,custom:'Свой размер'}
 obj.mode=obj.mode||'inherit'
 obj.size=obj.size||'inherit'
 obj.aspect=obj.aspect!==false
 const note=document.createElement('label')
 function picker(label,key,values){
  const list=Object.keys(values)
  const b=button('',()=>b.cycle(1))
  b.id='win-'+key
  b.cycle=d=>{
   const v=list[(list.indexOf(String(obj[key]))+d+list.length)%list.length]
   obj[key]=key==='aspect'?v==='true':v
   b.textContent=values[v]+'   ›'
   if(d)describe()
  }
  b.cycle(0)
  const row=line(label,b)
  area.append(row)
  return row
 }
 obj.keys=obj.keys||'off'
 picker('Геймпад 1 → клавиатура','keys',{off:'Выкл.',arrows:'Стрелки + пробел',wasd:'WASD + пробел'})
 picker('Запуск','mode',{inherit:'По умолчанию',...modeNames})
 picker('Размер','size',sizes)
 const aspect=picker('Сохранять пропорции','aspect',{true:'Да',false:'Нет'})
 obj.ratio=obj.ratio||'auto';obj.anchor=obj.anchor||'center';obj.monitor=obj.monitor||'current';obj.frame=obj.frame||'dark'
 picker('Пропорции','ratio',{auto:'Исходные','4:3':'4:3','16:9':'16:9','16:10':'16:10'})
 picker('Положение','anchor',{center:'Центр',top:'Сверху',bottom:'Снизу',left:'Слева',right:'Справа'})
 picker('Монитор поверх NOVA','monitor',{current:'Текущий',1:'1',2:'2',3:'3'})
 obj.mirror=obj.mirror||'off'
 picker('Лупа поверх · Aero','mirror',{off:'Выкл.',on:'Без мыши · тест'})
 picker('Рамка внутри NOVA','frame',{dark:'Чёрная',blue:'Индиго',grey:'Графит'})
 const dims=line('Ш × В')
 area.append(dims,note)
 for(const [key,def] of [['width',1280],['height',720]]){
  const input=document.createElement('input')
  input.value=String(obj[key]||def)
  input.maxLength=5;input.inputMode='numeric'
  input.setAttribute('aria-label',key==='width'?'Ширина':'Высота')
  input.id='win-'+key
  input.oninput=()=>obj[key]=input.value
  if(key==='height')dims.append('×')
  dims.append(input)
 }
 function describe(){
  const mode=obj.mode==='inherit'?state.prefs.mode:obj.mode
  const size=obj.size==='inherit'?state.prefs.scale:obj.size
  dims.hidden=size!=='custom'
  if(dims.hidden){obj.width=Number($('#win-width').value)||1280;obj.height=Number($('#win-height').value)||720}
  aspect.hidden=size==='native'
  const hint=size==='auto'?'Увеличивает окна меньше 65% доступной ширины и высоты.':size==='custom'?'От 120 до 16384 пикселей. Размер ограничен экраном.':''
  note.textContent=(obj.mirror==='on'&&mode==='above'?'Лупа для геймпада и клавиатуры. Выход Ctrl + Shift + F10. ':'')+modeNames[mode]+' · '+sizes[size]+'. '+hint+(mode==='inside'?' Включите в игре оконный режим.':'')
 }
 describe()
}

function extras(){
 show('Оформление и запуск');dialog.className='extras16'
 const p={...state.prefs}
 function cycle(label,key,values){
  const b=button('',()=>b.cycle(1))
  b.cycle=d=>{
   p[key]=values[(values.indexOf(p[key])+values.length+d)%values.length]
   b.textContent=(typeof p[key]==='boolean'?(p[key]?'Вкл.':'Выкл.'):p[key])+'  ›'
  }
  b.cycle(0);line(label,b)
 }
 cycle('Размер текста, %','uiSize',[90,100,110,120])
 cycle('Анимация обложек','animated',[false,true])
 cycle('FPS в аркадах','showFps',[false,true])
 cycle('Количество копий','copies',[3,5,10,20])
 choice('Сохранить',()=>update('prefs',p),'primary').focus()
 const start=dialog.lastChild
 choice('Выбрать фото профиля',()=>update('themeFile','photo'))
 choice('Обои библиотеки',()=>update('themeFile','background'))
 choice('Видеофон · WebM до 8 МБ',()=>update('themeFile','movie'))
 choice('Сбросить фото и обои',()=>update('themeFile','clear'))
 choice('Логотип и название',branding)
 choice('Порядок карточек',arrange)
 const actions=document.createElement('div');actions.className='pairs15'
 while(start.nextElementSibling)actions.append(start.nextElementSibling)
 dialog.append(actions)
 choice('Назад',menu)
 for(const entry of [...actions.children,dialog.lastChild]){
  const go=entry.onclick
  entry.onclick=async()=>{
   if(Object.keys(p).some(k=>p[k]!==state.prefs[k])){
    const result=await call('prefs',p)
    if(!result)return
    state=result;render(items[index]?.id)
   }
   go()
  }
 }
}
function arrange(){
 const ids=state.games.map(g=>g.id),list=[...new Set([...(state.order||[]).filter(id=>ids.includes(id)),...ids])]
 function draw(pos=0){
  show('Порядок карточек')
  note('Выберите игру и двигайте её стрелками ← →')
  list.forEach((id,i)=>{
   const b=choice((i+1)+'   '+state.games.find(g=>g.id===id).name,()=>b.cycle(-1))
   b.cycle=d=>{
    const j=Math.max(0,Math.min(list.length-1,i+d))
    list.splice(j,0,...list.splice(i,1));draw(j)
   }
   if(i===pos)b.focus()
  })
  choice('Сохранить порядок',()=>update('order',list),'primary')
  choice('Назад',extras)
 }
 draw()
}
async function saves(id){
 const g=state.games.find(g=>g.id===id)
 show('Сохранения · '+g.name)
 note(g.saveDir||'Выберите отдельную папку сохранений этой игры. Копии хранятся в текущем профиле.')
 async function send(action,version){
  const result=await call('saves',{action,id,version})
  if(result){state=result;Arcade.enrich(state);saves(id)}
 }
 choice('Выбрать папку',()=>send('select')).focus()
 if(g.saveDir){
  choice('Копировать после выхода · '+(g.autoSave?'Да':'Нет'),()=>send('auto'))
  choice('Создать копию',()=>send('snapshot'),'primary')
  choice('Скопировать на флешку…',()=>send('usb'))
  const el=note('Локальные копии')
  const versions=await call('saves',{action:'list',id})
  if(!el.isConnected)return
  for(const v of versions||[])choice('↺   '+v,()=>confirmAction('Восстановить копию?','NOVA сохранит текущие данные и заменит совпадающие файлы. Новые файлы останутся.','Восстановить',()=>send('restore',v)))
 }
 choice('Назад',()=>edit(g))
}
function health(){
 show('Обслуживание · 0.22'+(state.safe?' · Безопасный режим':''))
 dialog.className='maintenance'
 const report=note('Безопасный запуск — Safe.cmd. Перед откатом восстановите библиотеку старой версии по инструкции в README.txt.')
 report.style.whiteSpace='pre-wrap';report.style.overflowWrap='anywhere'
 const read=async op=>{report.textContent='Подождите…';const r=await call(op);report.textContent=r||'Действие не выполнено'}
 choice('Проверить файлы сборки',()=>read('check')).focus()
 choice('Журнал ошибок',()=>read('logs'))
 choice('Очистить кэш интерфейса',()=>read('cache'))
 choice('Датчики температуры',()=>read('sensors'))
 choice('Подобрать настройки',async()=>{
  const m=await call('monitor')
  if(!m)return
  const weak=!m.ram||m.ram<=4||m.cores<=2
  confirmAction('Применить настройки?',weak?'Экономный режим, 30 кадров/с, без анимаций.':'Стандартная графика, 60 кадров/с, плавные переходы.','Применить',()=>update('prefs',{...state.prefs,quality:weak?'eco':'standard',fps:weak?30:60,motion:weak?'off':'normal'}))
 })
 choice('Обновления с GitHub',()=>checkRelease())
 choice('Восстановить библиотеку',()=>confirmAction('Вернуть предыдущее состояние?','Заменит библиотеку и настройки всех профилей предыдущей копией.','Восстановить',()=>update('recover')))
 choice('Распаковать обновление из ZIP',()=>confirmAction('Установка рядом с NOVA','Используйте только доверенный архив. После проверки файлов закройте NOVA и откройте NOVA.cmd из новой папки.','Выбрать ZIP',async()=>{
  const result=await call('install')
  if(result){show('Готово');note(result);choice('Закрыть',closeDialog).focus()}
 }))
 choice('Назад',menu)
}
function padPrefs(slot){
 show('Геймпад '+(slot+1))
 const p=state.prefs,slots={...p.slots},v={dead:p.dead,...slots[slot]}
 for(const [k,text,steps] of [['dead','Мёртвая зона, %',[10,20,25,30,45,55,65]]]){
  const b=button('',()=>b.cycle(1))
  b.cycle=d=>{v[k]=steps[(steps.indexOf(v[k])+steps.length+d)%steps.length];b.textContent=v[k]+'  ›'}
  b.cycle(0);line(text,b)
 }
 choice('Применить',()=>update('prefs',{...p,slots:{...slots,[slot]:v}}),'primary').focus()
 choice('Назад',controls)
}

function live(g){
 return (g.seconds||0)+(g.id===state.timer?Math.max(0,Math.floor(Date.now()/1000-state.asOf)):0)
}
function updateWebButton(){
 const web=$('#stopWeb')
 web.hidden=!state.timer||!!state.current
 web.textContent='■  Завершить веб-сеанс'
}
$('#stopWeb').onclick=()=>update('stopWeb')
function coverStyle(img,g){
 const mask=g.shape||'original'
 const compact=mask==='original'&&g.fit!=='cover'&&!g.builtin
 const z=Number(g.zoom||100)*(compact ? .73 : 1)
 img.classList.toggle('compactIcon',compact)
 const shapes={star:'polygon(50% 0,62% 34%,99% 36%,70% 58%,80% 96%,50% 74%,20% 96%,30% 58%,1% 36%,38% 34%)',hex:'polygon(25% 3%,75% 3%,100% 50%,75% 97%,25% 97%,0 50%)',diamond:'polygon(50% 0,100% 50%,50% 100%,0 50%)'}
 img.style.objectFit=g.builtin&&g.image===artPack[g.id]&&mask==='original'?'cover':g.fit||'contain'
 img.style.clipPath=shapes[mask]||'none'
 img.style.borderRadius=mask==='circle'?'50%':mask==='round'?(g.radius??22)+'%':'0'
 img.style.width=(mask==='original'?z:z*11/15)+'%'
 img.style.height=z+'%'
 img.style.left=(100-parseFloat(img.style.width))/2+'%'
 if(mask!=='original'){
  img.style.setProperty('--scale',z/100)
  img.classList.add('shaped')
 }else img.classList.remove('shaped')
 img.style.top=((100-z)/2-(compact?6:0))+'%'
}
function design(obj,src,exe){
 const panel=document.createElement('div');panel.className='studio'
 const box=document.createElement('div');box.className='preview15'
 const pic=document.createElement('img');box.append(pic)
 const tools=document.createElement('div');panel.append(box,tools);dialog.append(panel)
 function draw(){pic.src=obj.image||src||'';pic.hidden=!obj.image&&!src;coverStyle(pic,obj)}
 function picture(value){obj.image=value;obj.blank=!value;trim.disabled=!value;draw()}
 const browse=button('Из файла',async()=>{const v=await call('pick','image');if(v)picture(v)})
 const auto=button('Из EXE',async()=>{const v=await call('icon',exe.value);if(v)picture(v)})
 const trim=button('Убрать поля',async()=>{
  const value=await call('trimIcon',obj.image)
  if(value)picture(value)
 })
 trim.disabled=!obj.image
 auto.hidden=!exe
 tools.append(line(browse,auto,trim,button('Сброс',()=>picture(''))))
 function cycle(text,key,values,initial){
  const b=button('',()=>b.cycle(1)),keys=Object.keys(values)
  obj[key]=obj[key]??initial
  b.cycle=d=>{
   const v=keys[(keys.indexOf(String(obj[key]))+keys.length+d)%keys.length]
   obj[key]=typeof initial==='number'?Number(v):v
   if(key==='radius'&&d&&obj.shape!=='round'){
    obj.fit='cover';tools.querySelector('[data-design=fit]').cycle(0)
    obj.shape='round';tools.querySelector('button[data-design="shape"]').cycle(0)
   }
   if(d&&key==='shape'&&v!=='original'){
    obj.fit='cover';tools.querySelector('[data-design=fit]').cycle(0)
   }
   b.dataset.design=key
   b.textContent=text+' · '+values[v]
   draw()
  }
  b.cycle(0);tools.append(b)
 }
 cycle('Маска','shape',{original:'Карточка',square:'Квадрат',circle:'Круг',round:'Скругление',star:'Звезда',hex:'Шестиугольник',diamond:'Ромб'},'original')
 cycle('Размер','zoom',Object.fromEntries([35,50,60,70,80,90,100,110,125,150].map(x=>[x,x+'%'])),100)
 cycle('Края','radius',Object.fromEntries([0,5,10,15,22,30,40,50].map(x=>[x,x+'%'])),22)
 cycle('Подгонка','fit',{contain:'Целиком',cover:'Заполнить'},'contain')
 const desc=document.createElement('input');desc.placeholder='Описание игры';desc.maxLength=512;desc.value=obj.description||''
 desc.oninput=()=>obj.description=desc.value
 line(desc)
 const wall=button('',async()=>{const v=await call('pick','wall');if(v){obj.wall=v;wallPreview()}})
 function wallPreview(){wall.textContent=obj.wall?'Заменить фон':'Выбрать фон';wall.style.backgroundImage=obj.wall?'linear-gradient(#10112888,#10112888),url('+obj.wall+')':'';wall.style.backgroundSize='cover'}
 wallPreview();line(wall,button('Убрать фон',()=>{obj.wall='';wallPreview()}))
 return auto
}
function removeGame(g){
 confirmAction('Удалить «'+g.name+'»?','Карточка исчезнет из библиотеки. Файлы на диске останутся.'+(g.builtin?' Вернуть игру можно бесплатно через магазин.':g.kind==='android'?' Приложение останется в LDPlayer.':''),'Удалить',()=>update(g.builtin?'removeArcade':'delete',g.id))
}
function gameDesign(g){
 show('Оформление · '+g.name)
 const obj={id:g.id,builtin:!!g.builtin,...(g.builtin?state.owned[g.id]:g)}
 design(obj,g.builtin?Arcade.art(g.id):'')
 if(g.builtin)choice('Открыть в магазине',()=>Arcade.shop(g.id))
 else choice('Изменить параметры запуска',()=>edit(g))
 line(button('Удалить',()=>removeGame(g),'danger'),button('Назад',closeDialog),button('Сохранить',()=>update('customize',obj),'primary')).lastChild.focus()
}
function branding(){
 show('Логотип и название')
 const name=document.createElement('input');name.maxLength=18;name.value=state.brand||'NOVA'
 line(name)
 const save=extra=>update('branding',{name:name.value,...extra})
 choice('Сохранить название',()=>save({}),'primary')
 choice('Выбрать логотип и сохранить',()=>save({choose:true}))
 choice('Вернуть стандартный знак',()=>save({reset:true}))
 choice('Назад',extras)
 name.focus()
}
function portrait(){
 const p=state.player
 const top=state.games.filter(g=>g.last||g.plays||g.seconds||g.id===state.timer).sort((a,b)=>live(b)-live(a))
 const total=top.reduce((sum,g)=>sum+live(g),0)
 const badges=state.unlocked||[]
 const xp=Math.floor(total/60)+badges.length*50+top.reduce((n,g)=>n+(g.best||0),0)
 const level=Math.floor(xp/500)+1
 const rank=['Новичок','Искатель','Пилот','Мастер','Чемпион','Легенда'][Math.min(5,Math.floor(Math.sqrt(xp/160)))]
 show('Профиль игрока');dialog.className='portrait'
 const leaveProfile=button('‹  Назад',closeDialog,'profileExit')
 dialog.firstChild.append(leaveProfile)
 const banner=document.createElement('div');banner.className='passport'
 banner.innerHTML='<b></b><div><h3></h3><strong></strong><span></span><div class="meter"><i></i></div></div>'
 const avatar=banner.firstChild
 if(state.photo)avatar.style.backgroundImage='url('+state.photo+')'
 else avatar.textContent=p.avatar
 if(state.background)banner.style.backgroundImage='linear-gradient(105deg,#16153bc9,#21153977),url('+state.background+')'
 banner.querySelector('h3').textContent=p.name
 banner.querySelector('strong').textContent='✦  '+(p.title||rank)
 banner.querySelector('span').textContent='Уровень '+level+'   ·   '+xp+' XP   ·   '+duration(total)
 banner.querySelector('i').style.width=xp%500/5+'%'
 dialog.append(banner)
 note(top.length?'Больше всего времени в играх':'Запусти игру, и здесь появится твой топ.')
 top.slice(0,4).forEach((g,i)=>{
  const r=document.createElement('div');r.className='podium'
  const title=document.createElement('b'),time=document.createElement('span'),icon=document.createElement('div')
  title.textContent=(i+1)+'   '+g.name;time.textContent=duration(live(g))
  if(g.image)icon.style.backgroundImage='url('+g.image+')'
  else icon.textContent=g.name[0]
  r.style.setProperty('--progress',Math.round(live(g)/Math.max(1,live(top[0]))*100)+'%')
  r.append(icon,title,time);dialog.append(r)
 })
 line(button('Достижения',stats),button('Титул',customTitle),button('Фото',()=>update('themeFile','photo')),button('Сменить игрока',switchPlayer,'primary')).firstChild.focus({preventScroll:true})
 dialog.scrollTop=0
}
async function romImport(){
 show('Каталог с диска или флешки');dialog.className='systems'
 note('Выберите систему, затем EXE установленного эмулятора и папку своих игр. NOVA найдёт до 100 новых игр. Положите рядом с файлом игры одноимённую обложку PNG, JPG или WebP.')
 for(const platform of ['NES','SNES','Mega Drive','PS1','PS2','PSP','Game Boy Advance','Game Boy','Nintendo 64']){
  choice(platform,async()=>{
   const result=await call('romCatalog',platform)
   if(result){state=result;browse('sys:'+platform);error('Добавлено игр · '+result.added)}
  })
 }
 choice('Назад',emulators);dialog.querySelector('button').focus()
}

const musicPlayer=new Audio()
musicPlayer.loop=true
let musicTitle=''
async function media(offset=0){
 show('Галерея и музыка')
 const title=note(musicTitle||'Фоновая музыка · OGG или WAV до 16 МБ')
 const toggle=button(musicPlayer.paused?'Включить':'Пауза',play)
 async function play(){
  if(!musicPlayer.src)return error('Сначала выберите трек')
  try{
   if(musicPlayer.paused)await musicPlayer.play()
   else musicPlayer.pause()
   toggle.textContent=musicPlayer.paused?'Продолжить':'Пауза'
  }catch(e){error('Аудиофайл не поддерживается')}
 }
 line(button('Выбрать трек',async()=>{
  const song=await call('music')
  if(!song)return
  musicPlayer.src=song.src;musicPlayer.volume=.35
  musicTitle=title.textContent=song.name;await play()
 }),toggle,button('Тише',()=>musicPlayer.volume=Math.max(0,musicPlayer.volume-.1)),button('Громче',()=>musicPlayer.volume=Math.min(1,musicPlayer.volume+.1))).firstChild.focus()
 const shots=await call('gallery',offset)
 if(!shots||!title.isConnected||!dialog.open)return
 if(!shots.length)note('Здесь пока нет снимков.')
 for(const shot of shots){
  const b=choice(shot.name,()=>{
   show(shot.name)
   const img=new Image();img.src=shot.image;img.className='photoView'
   dialog.append(img);choice('В галерею',()=>media(offset)).focus()
  })
  const img=new Image();img.src=shot.image;b.prepend(img)
 }
 line(button('К системе',system),...(offset?[button('Назад',()=>media(offset-4))]:[]),...(shots.length===4?[button('Далее',()=>media(offset+4))]:[]))
}

let remoteTimeout
function remoteAction(key){
 if(!state||busy||dialog.open||state.current||document.hidden)return
 if(Arcade.active()){
  Arcade.remote(key);return
 }
 if(key==='left'||key==='right')inputAction(key)
 if(key==='ok'&&items[index]?.builtin&&!['universe','chip8'].includes(items[index].id))activate()
}
async function phone(start=false){
 const status=await call('phone',start)
 if(!status)return
 show('Пульт телефона')
 note('Только для доверенной домашней сети. Пульт работает 15 минут по HTTP без шифрования. Доступны выбор карточки и встроенные игры.')
 if(status.address){
  note('Откройте на телефоне http://'+status.address+'   ·   Код '+status.pin)
  choice('К библиотеке',closeDialog,'primary').focus()
  choice('Выключить пульт',()=>phone('stop'))
 }else choice('Включить на 15 минут',()=>phone(true),'primary').focus()
 choice('К системе',system)
}
function announceBadges(old,result){
 const badges={first:'Первый запуск',ten:'Коллекционер',five:'Исследователь',design:'Дизайнер',pad:'Консольщик'}
 const earned=(result.unlocked||[]).filter(k=>badges[k]&&!old.unlocked?.includes(k))
 if(earned.length)setTimeout(()=>{if(!dialog.open&&!Arcade.active())error('★ '+earned.map(k=>badges[k]).join(' · '))},600)
}
function customTitle(){
 show('Титул игрока')
 note('Оставь поле пустым, чтобы титул менялся вместе с опытом.')
 const field=document.createElement('input');field.maxLength=24;field.value=state.player.title||'';field.placeholder='Автоматически'
 line(field)
 line(button('Назад',portrait),button('Сохранить',()=>update('title',field.value),'primary'))
 field.focus()
}
async function checkRelease(action='check'){
 show('Обновления NOVA')
 const label=note(action==='check'?'Проверяю выпуски на GitHub…':'Загрузка и проверка SHA-256…')
 choice('Назад',health).focus()
 let status=await call('release',action)
 while(status?.waiting&&dialog.open&&label.isConnected){
  await new Promise(resolve=>setTimeout(resolve,650))
  status=await request('release','poll')
 }
 if(!status||!dialog.open||!label.isConnected)return
 if(status.message){label.textContent=status.message;return}
 label.textContent='Версия '+status.version+' будет установлена в отдельную папку. Старая версия останется на диске.'
 choice('Загрузить и распаковать',()=>checkRelease('download'),'primary')
}
let sleepTimer
function sleepOptions(){
 if(sleepTimer){clearTimeout(sleepTimer);sleepTimer=null;return powerMenu()}
 show('Таймер сна')
 note('По окончании таймера Windows запросит подтверждение. Во время игры NOVA дождётся возврата в библиотеку.')
 function prompt(){
  if(dialog.open||state.current||state.timer||document.hidden||Arcade.active()||busy){
   sleepTimer=setTimeout(prompt,5000);return
  }
  sleepTimer=null
  update('power','sleep')
 }
 for(const minutes of [15,30,60,90])choice(minutes+' мин',()=>{
  sleepTimer=setTimeout(prompt,minutes*60000);closeDialog();error('Таймер сна · '+minutes+' мин')
 })
 choice('Назад',powerMenu).focus()
}
