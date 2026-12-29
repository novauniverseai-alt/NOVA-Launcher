const $=s=>document.querySelector(s), dialog=$('dialog'), rail=$('section'), toast=$('output')
let state,items=[],index=0,favorites=false,busy=false,timer,padName='',draft
let connectedPads=[]
function controller(name,pads=[]){
 connectedPads=pads
 for(const key of document.querySelectorAll('footer kbd'))key.textContent=padHint(key.dataset.action,key.dataset.base)
 if(padName&&padName!==name)error('Изменилось подключение геймпада')
 padName=name
 $('#pad').classList.toggle('live',!!name)
 $('#pad').title=name||'Геймпад не подключён'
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
 if(dialog.open&&dialog.querySelector('#exe')&&typeof request==='function'){
  if(dialog.dataset.waiting)request('cancelForm',null)
  delete dialog.dataset.waiting
  request('discard',null)
 }
 keyboardOff();dialog.close();toast.hidden=true;document.body.append(toast)
}
async function update(op,arg){
 let result=await call(op,arg)
 if(!result)return
 let key=op==='save'?result.saved:items[index]?.id
 if(op==='save'||op==='profile'||op==='import'){favorites=false;filter='';query=''}
 if(op==='profile'){index=0;key=result.selected}
 if(!state)key=result.selected
 state=result;closeDialog();render(key)
}
function sessionEnded(){
 if(busy){setTimeout(sessionEnded,100);return}
 refresh()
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
 closeDialog();dialog.className='';dialog.innerHTML='<h2></h2>';dialog.firstChild.textContent=title;dialog.showModal()
}
function render(key){
 const p=state.prefs
 Arcade.enrich(state)
 appearance(p)
 document.documentElement.style.setProperty('--accent',p.color)
 document.documentElement.style.setProperty('--speed',({normal:270,fast:145,off:0})[p.motion]+'ms')
 $('#all').classList.toggle('on',!favorites);$('#stars').classList.toggle('on',favorites)
 items=state.games.filter(g=>(!favorites||g.fav)&&matches(g))
 if(filter==='recent')items.sort((a,b)=>b.last-a.last)
 else if(p.sort==='manual'){const pos=g=>(state.order||[]).indexOf(g.id);items.sort((a,b)=>(pos(a)<0?1e6:pos(a))-(pos(b)<0?1e6:pos(b)))}
 else if(p.sort==='recent')items.sort((a,b)=>b.last-a.last)
 else if(p.sort==='name')items.sort((a,b)=>a.name.localeCompare(b.name,'ru'))
 else if(p.sort==='time')items.sort((a,b)=>b.seconds-a.seconds)
 document.body.classList.toggle('empty',!items.length)
 rail.textContent=''
 for(const [i,g] of [...items,null].entries()){
  const tile=button('',()=>{if(index===i)activate();else select(i)},'tile'+(g?'':' add'))
  if(g?.missing)tile.classList.add('missing')
  tile.tabIndex=-1;tile.title=g?.name||'Добавить игру'
  tile.oncontextmenu=e=>{e.preventDefault();select(i);edit(g)}
  if(!g)tile.innerHTML='<b>＋</b>Добавить игру'
  else{
   const cover=document.createElement(g.image?'img':'b')
   if(g.image){cover.loading='lazy';if(!state.current||!document.hidden)cover.src=g.image}
   else if(g.kind==='web')cover.append(icon('globe'))
   else cover.textContent=Array.from(g.name)[0].toUpperCase()
   const caption=document.createElement('span')
   caption.textContent=g.name
   const hue=Array.from(g.name).reduce((a,c)=>a+c.codePointAt(0)*17,203)%360
   tile.style.setProperty('--hue',hue)
   tile.append(cover,caption)
   if(g.fav){let star=document.createElement('i');star.textContent='★';tile.append(star)}
  }
  rail.append(tile)
 }
 const found=items.findIndex(g=>g.id===key)
 select(found>=0?found:Math.min(index,items.length))
}
function select(i){
 if(document.activeElement.tagName==='BUTTON')document.activeElement.blur()
 index=Math.min(items.length,Math.max(0,i))
 rail.querySelector('.active')?.classList.remove('active')
 const tile=rail.children[index];tile.classList.add('active')
 const moving=state.prefs.quality!=='eco'&&!state.current&&state.prefs.motion!=='off'&&!matchMedia('(prefers-reduced-motion:reduce)').matches
 const grid=state.prefs.layout==='grid'
 scrollRail(grid?0:tile.offsetLeft-innerWidth*.06,grid?Math.floor(index/6)*rail.clientHeight/2:0,moving)
 const g=items[index],empty=!items.length
 $('small').textContent=g?(g.fav?'★  ':'')+(index+1)+' / '+items.length:empty?'NOVA  /  '+(favorites?'Избранное':'Библиотека'):'Новая игра'
 $('h1').textContent=g?.name||(empty?(favorites?'Здесь пока пусто':'Добро пожаловать'):'Добавить игру')
 $('p').textContent=g?(state.current===g.id?'Игра запущена':g.seconds?'В игре  ·  '+Math.floor(g.seconds/3600)+' ч '+Math.floor(g.seconds%3600/60)+' мин':'Ещё не запускалась'):
 empty&&favorites?'Отметьте игру звёздочкой в библиотеке.':'Выберите файл .exe, укажите название и обложку.'
 detail(g)
 hero(g)
 const info=$('#info');info.classList.remove('enter');void info.offsetWidth;info.classList.add('enter')
 const f=$('footer');f.textContent=''
 function hint(k,name,action){
  const b=button(name,()=>inputAction(action)),key=document.createElement('kbd');key.dataset.base=k;key.dataset.action=action;key.textContent=padHint(action,k);b.prepend(key);f.append(b)
 }
 hint('−','Меню','menu');hint('+','Настройки','settings')
 if(g){hint('Y',g.fav?'Убрать звезду':'В избранное','favorite');hint('X',g.builtin?'Магазин':'Изменить','edit')}
 hint(state.prefs.swap?'A':'B',(favorites||filter||query)?'Назад':'Питание','back')
 hint(state.prefs.swap?'B':'A',state.current?'К игре':g?(g.missing||g.review?'Изменить':g.kind==='web'?'Открыть':'Играть'):noMatch()?'Все игры':'Добавить','ok')
}
function confirmAction(title,msg,label,action){
 show(title);const p=document.createElement('p');p.textContent=msg;dialog.append(p)
 line(button('Отмена',closeDialog),button(label,action,'danger')).firstChild.focus()
}
function quit(){powerMenu()}
function leave(){confirmAction('Выйти из NOVA?',state.current?'Игра останется открытой. Время текущего сеанса не сохранится.':'Библиотека и настройки сохранены.','Выйти',()=>call('exit'))}
function gameMenu(){if(state?.current&&!dialog.open)activate()}
function activate(){
 if(state.current){
  session()
  line(button('Продолжить',()=>update('resume'),'primary'),button('Закрыть игру',()=>confirmAction('Закрыть игру?','Сохраните прогресс перед выходом. Игра может запросить подтверждение.','Закрыть игру',()=>update('close'))),button('Назад',closeDialog)).firstChild.focus()
  return
 }
 let g=items[index]
 if(!g)return noMatch()?browse():edit()
 if(g.builtin)return Arcade.start(g.id)
 if(g.review||g.missing)return edit(g)
 update('play',g.id)
}
function edit(g){
 if(g?.builtin)return Arcade.shop(g.id)
 show(g?.id?'Изменить игру':'Добавить игру')
 let obj={name:'',exe:'',folder:'',image:'',...g},fields={}
 const localOnly=[]
 const local=actionButton('Файл EXE',()=>switchKind(false),'screen')
 const site=actionButton('Сайт',()=>switchKind(true),'globe')
 local.id='fileSource';site.id='webSource'
 const switcher=line(local,site);switcher.className='source-switch';switcher.hidden=!!g?.id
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
   'Сайт откроется в вашем браузере. Не добавляйте ссылки с паролями или ключами доступа.'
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
   if(path){el.value=path;if(key==='exe')suggest()}
  }))
 }
 function suggest(){
  const path=fields.exe.value.split('"').join(''),pos=Math.max(path.lastIndexOf('\\'),path.lastIndexOf('/'))
  fields.folder.value=path.slice(0,pos+1)
  if(!fields.name.value)fields.name.value=path.slice(pos+1).replace(/\.exe$/i,'')
 }
 fields.exe.onchange=suggest
 const preview=document.createElement('img')
 function picture(src){obj.image=src;preview.hidden=!src;preview.src=src||''}
 picture(obj.image)
 const images=line(preview,button('Выбрать обложку',async()=>{let img=await call('pick','image');if(img)picture(img)}),button('Из EXE',async()=>{let img=await call('icon',fields.exe.value);if(img)picture(img)}),button('Сброс',()=>{picture('');obj.blank=true}))
 windowOptions(obj)
 localOnly.push(images.children[2],dialog.querySelector('.windowOptions'))
 const more=document.createElement('details')
 more.open=!!g?.rom||!!g?.review
 more.innerHTML='<summary>Описание, фон и эмулятор</summary>'
 dialog.append(more)
 for(const [key,label] of Object.entries({category:'Коллекция',description:'Описание',args:'Аргументы запуска',platform:'Платформа (например, PS1)',rom:'Файл игры для эмулятора'})){
  const el=document.createElement('input');el.placeholder=label;el.value=obj[key]||'';fields[key]=el
  const row=line(el);more.append(row)
  if(!['category','description'].includes(key))localOnly.push(row)
  if(key==='rom')row.append(button('Обзор',async()=>{let path=await call('pick','rom');if(path)el.value=path}))
 }
 const bg=button(obj.wall?'Заменить фон':'Выбрать фон',async()=>{let img=await call('pick','wall');if(img){obj.wall=img;bg.textContent='Фон выбран'}})
 more.append(line(bg,button('Убрать фон',()=>{obj.wall='';bg.textContent='Выбрать фон'})))
 function switchKind(web){
  keyboardOff()
  if(!web&&dialog.dataset.waiting){request('cancelForm',null);delete dialog.dataset.waiting;explain()}
  obj.kind=web?'web':undefined
  for(const el of localOnly)el.hidden=web
  block.hidden=!web
  site.classList.toggle('selected',web);local.classList.toggle('selected',!web)
  fields.name.placeholder=web?'Если пусто, используем домен':'Название игры'
  more.firstChild.textContent=web?'Коллекция, описание и фон':'Описание, фон и эмулятор'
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
 let row=line(button('Отмена',closeDialog),button('Сохранить',save,'primary'))
 if(g?.id)row.prepend(button('Удалить',()=>confirmAction('Убрать игру?','Файлы на диске сохранятся.','Убрать из библиотеки',()=>update('delete',g.id)),'danger'))
 if(!obj.kind)fields.exe.parentElement.querySelector('button').focus()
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
   b.textContent=values[value]+'  ›'
  }
  cycle(0);b.cycle=cycle;line(label,b)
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
 option('Вибрация','rumble',yn)
 option('Правый стик как мышь','cursor',yn)
 option('Полупрозрачное меню','overlay',yn)
 option('Заставка при запуске','boot',yn)
 option('Заставка при простое','idle',{0:'Нет',1:'1 мин',5:'5 мин',15:'15 мин'})
 option('Окно EXE','mode',modeNames)
 option('Размер EXE','scale',sizeNames)
 option('Игры магазина','arcadeMode',{inside:'Внутри NOVA',above:'Панель поверх'})
 option('Масштаб аркады','arcadeScale',{70:'70%',85:'85%',100:'100%'})
 const groups=[['Экран',[0,1,2,3,7,10]],['Система',[8,9,11,14,15,16]],['Геймпад',[4,5,6,12,13]],['Запуск',[17,18,19,20]]]
 const rows=[...dialog.querySelectorAll('.line')]
 const tabs=line();tabs.className='tabs';dialog.firstChild.after(tabs)
 const launchNote=document.createElement('label')
 launchNote.textContent='Для конкретной игры откройте F2 → «Окно игры». Встраивание рассчитано на оконный режим. Возврат — Ctrl + Shift + F10.'
 dialog.append(launchNote)
 function group(k){
  launchNote.hidden=k!==3
  rows.forEach((row,i)=>row.hidden=!groups[k][1].includes(i))
  ;[...tabs.children].forEach((t,i)=>t.classList.toggle('chosen',i===k))
 }
 groups.forEach(([title],i)=>tabs.append(button(title,()=>group(i))))
 group(0)
 let note=document.createElement('label');note.textContent=(padName||'Геймпад не подключён')+' · Для возврата удерживайте Select и Start (− и +) одну секунду.';dialog.append(note)
 line(button('Отмена',closeDialog),button('Применить',()=>update('prefs',draft),'primary'))
 tabs.firstChild.focus()
}
function tab(v){filter='';query='';favorites=v;index=0;render()}
function inputAction(a){
 if(Arcade.input(a))return
 if(!state||busy)return
 if(wake())return
 sound(a)
 if(keysPanel)return keyAction(a)
 if(dialog.open){
  const active=document.activeElement
  if(a==='back')return closeDialog()
  const tabs=dialog.querySelector('.tabs')
  if(tabs&&(['prev','next'].includes(a)||(tabs.contains(active)&&['left','right'].includes(a)))){
   const choices=[...tabs.children],pos=choices.findIndex(b=>b.classList.contains('chosen'))
   const dest=choices[(pos+(['prev','left'].includes(a)?-1:1)+choices.length)%choices.length]
   dest.click();dest.focus();return
  }
  if(tabs&&tabs.contains(active)&&a==='down'){
   dialog.querySelector('.line:not([hidden]) button').focus();return
  }
  if(a==='ok')return active.tagName==='INPUT'?keyboard(active):active.click()
  if(!['left','right','up','down'].includes(a))return
  if(dialog.classList.contains('dashboard')&&['up','down'].includes(a)){
   const rows=[...dialog.querySelectorAll('.line,dialog > button')]
   const row=active.closest('.line')||active,idx=rows.indexOf(row)
   if(idx>=0){
    const target=rows[(idx+(a==='up'?-1:1)+rows.length)%rows.length]
    const controls=target.querySelectorAll('input,button')
    ;(controls[active===row.lastChild?1:0]||controls[0]||target).focus()
    return
   }
  }
  const delta=['left','up'].includes(a)?-1:1
  if(active.cycle&&['left','right'].includes(a))return active.cycle(delta)
  let els=[...dialog.querySelectorAll('input,button,summary')].filter(el=>el.offsetWidth)
  els[(els.indexOf(active)+delta+els.length)%els.length].focus();return
 }
 if(!items.length&&['left','right','up','down','ok'].includes(a)&&!state.current){
  const options=[...document.querySelectorAll('#hero button,#shortcuts button')],pos=options.findIndex(b=>b.classList.contains('pointed'))
  if(a==='ok')return options[Math.max(pos,0)]?.click()
  const next=a==='down'?Math.min(options.length-1,pos+2):a==='up'?Math.max(0,pos-2):(pos+(a==='left'?-1:1)+options.length)%options.length
  options.forEach((b,i)=>b.classList.toggle('pointed',i===next))
  if(document.activeElement.tagName==='BUTTON')document.activeElement.blur()
  const hint=$('footer button:last-child')
  hint.lastChild.textContent=next?'Выбрать':noMatch()?'Все игры':'Добавить'
  return
 }
 const g=items[index]
 if(state.current&&a==='ok')return activate()
 if(a==='left'||a==='right')select(index+(a==='left'?-1:1))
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
 if(Arcade.keys(e))return
 if(e.key==='F5'){e.preventDefault();if(!dialog.open)Arcade.shop();return}
 if(wake()){e.preventDefault();return}
 if(keysPanel&&e.key==='Enter'){e.preventDefault();keyAction('ok');return}
 if(e.ctrlKey&&e.code==='KeyR'){e.preventDefault();return}
 if(e.ctrlKey&&e.code==='KeyF'&&!dialog.open&&state){e.preventDefault();quickSearch();return}
 if(e.ctrlKey||e.altKey||e.metaKey)return
 if(dialog.open&&e.target.tagName==='INPUT'&&['ArrowLeft','ArrowRight','x','y','s',' '].includes(e.key))return
 if(e.key==='Enter'&&e.target.tagName==='BUTTON'&&!rail.contains(e.target))return
 if(e.target.tagName==='SUMMARY'&&e.key==='Enter')return
 const action=({ArrowLeft:'left',ArrowRight:'right',ArrowUp:'up',ArrowDown:'down',Escape:'back',Enter:'ok',F4:'menu',F2:'edit',F3:'favorite',F1:'settings',PageUp:'prev',PageDown:'next'})[e.key]
 if(action){e.preventDefault();if(!e.repeat||['left','right','down','up'].includes(action))inputAction(action)}
}
rail.onwheel=e=>inputAction(e.deltaY>0?'right':'left')
$('#settings').onclick=settings;$('#quit').onclick=quit;$('#all').onclick=()=>tab(false);$('#stars').onclick=()=>tab(true)
function tick(){$('time').textContent=new Date().toLocaleTimeString('ru',{hour:'2-digit',minute:'2-digit'})}
tick();setInterval(tick,10000)


for(const event of ['dragover','drop'])window.addEventListener(event,e=>e.preventDefault())
let filter='',query='',keysPanel=null,rememberTimer,first=true,activity=Date.now(),audioCtx,frame=0
const clockText=n=>new Date(Math.max(0,n)*1000).toISOString().slice(11,19)
const duration=n=>Math.floor(n/3600)+' ч '+Math.floor(n%3600/60)+' мин'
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
 if(filter==='rom')return !!g.rom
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
 line(input,button('Найти',search,'primary'))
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
function emulators(){
 show('Эмуляторы')
 note('Укажите EXE установленного эмулятора и выберите файл игры в дополнительных полях. NOVA передаст путь после аргументов.')
 choice('Добавить',()=>edit({platform:'NES'}),'primary').focus()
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
function profiles(){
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
 const games=state.games.filter(g=>g.last).sort((a,b)=>b.last-a.last)
 note(state.player.name+'   ·   '+duration(games.reduce((s,g)=>s+g.seconds,0))+'   ·   Игр запущено '+games.length)
 const day=new Date(),date=[day.getFullYear(),String(day.getMonth()+1).padStart(2,'0'),String(day.getDate()).padStart(2,'0')].join('-'),days=state.days||{}
 const xp=games.reduce((sum,g)=>sum+Math.floor(g.seconds/60)+(g.best||0),0)+(state.unlocked||[]).length*50
 note('Уровень '+(1+Math.floor(xp/500))+'  ·  '+xp+' XP   ·   Сегодня '+duration(days[date]||0)+'  ·  Месяц '+duration(Object.keys(days).filter(k=>k.startsWith(date.slice(0,7))).reduce((s,k)=>s+days[k],0)))
 note('Топ по времени  ·  '+games.slice().sort((a,b)=>b.seconds-a.seconds).slice(0,3).map(g=>g.name).join(' / '))
 const earned=state.unlocked||[]
 for(const [id,label,ok] of [['first','Первый запуск',games.length],['ten','Коллекционер · 10 игр',state.games.length>=10],['five','Исследователь · 5 игр',games.length>=5],['design','Дизайнер',state.designed],['pad','Консольщик',state.connected||padName]])line((ok||earned.includes(id)?'★   ':'☆   ')+label)
 choice('Назад',menu).focus()
 for(const g of games)note(g.name+' · '+(g.kind==='web'?'Сайт':duration(g.seconds))+' · '+new Date(g.last*1000).toLocaleDateString('ru'))
}
function powerMenu(){
 show('Питание и выход')
 choice('Вернуться',closeDialog).focus()
 choice('Рабочий стол',()=>update('desktop'))
 choice('Закрыть NOVA',leave)
 for(const [mode,title] of [['sleep','Сон'],['restart','Перезагрузка'],['off','Выключение компьютера']])choice(title,()=>update('power',mode))
}
function session(){
 show('Игра запущена')
 const t=note('')
 const tick=()=>{if(t.isConnected&&dialog.open){t.textContent='Время сеанса   '+clockText(Date.now()/1000-state.started);setTimeout(tick,1000)}}
 tick()
 line(button('Звук −',()=>call('volume','down')),button('Без звука',()=>call('volume','mute')),button('Звук +',()=>call('volume','up')))
 line(button('Снимок экрана',()=>call('shot')),button('Нагрузка',system),button('Настройки',settings))
 const g=state.games.find(game=>game.id===state.current)
 if(g&&(!g.mode||g.mode==='inherit'?state.prefs.mode:g.mode)==='inside')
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
 choice('Автозапуск NOVA   ·   '+(state.autorun?'Вкл.':'Выкл.'),()=>confirmAction('Автозапуск',state.autorun?'Убрать NOVA из автозагрузки?':'Открывать NOVA при входе в Windows для текущего пользователя?',state.autorun?'Отключить':'Включить',()=>update('startup',!state.autorun)))
 choice('Снимок экрана через 1,2 с',()=>call('shot'))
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
function padHint(action,fallback){
 const p=connectedPads.find(p=>p.slot===0)
 if(!p)return fallback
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
function controls(){
 show('Геймпады')
 const report=note('Поиск устройств…')
 report.style.whiteSpace='pre-line'
 const map=document.createElement('div');map.className='padMap';dialog.append(map)
 const lights=[[78,65],[88,44],[68,44],[78,22],[37,23],[49,79],[57,23],[16,29],[63,76],[13,3],[87,3],[29,46],[29,86],[21,66],[37,66]]
 lights.forEach(([x,y])=>{const el=document.createElement('i');el.style.left=x+'%';el.style.top=y+'%';map.append(el)})
 const list=document.createElement('div');dialog.append(list)
 let signature='',activeId
 async function sample(){
  if(!report.isConnected||!dialog.open)return
  const r=await request('pads',null)
  if(!report.isConnected)return
  const key=JSON.stringify(r.map(p=>[p.instance,p.model,p.layout,p.slot]))
  if(signature!==key){
   signature=key;list.textContent=''
   for(const p of r){
    const title=(p.slot==null?'Настроить':('Игрок '+(p.slot+1)))+' · '+p.name+'  ›'
    list.append(button(title,()=>devicePanel(p),'wide'))
   }
  }
  const pressed=r.find(p=>p.keys.length||p.raw?.pressed.length)
  if(pressed)activeId=pressed.instance
  const current=r.find(p=>p.instance===activeId)||r[0],labels=padLabels(current)
  ;[...map.children].forEach((el,k)=>{
   el.textContent=labels[k];el.classList.toggle('lit',!!current?.keys.includes(k))
  })
  report.textContent=current?[current.name+' · '+layoutNames[current.layout]+' · '+(['Разряжен','Низкий заряд','Средний заряд','Полный заряд','Провод'][current.battery]||'Заряд неизвестен'),
   current.slot==null?'Выберите «Настроить» и назначьте кнопки.':current.keys.map(k=>labels[k]).join(' ')+'   '+(current.raw?current.raw.pressed.join(' '):current.axes.map(v=>Math.round(v/327.67)).join(' / '))].join('\n'):'Подключите геймпад по USB или Bluetooth'
  setTimeout(sample,100)
 }
 choice('Проверить кнопки · 10 секунд',()=>{
  report.dataset.testing='true'
  setTimeout(()=>delete report.dataset.testing,10000)
 }).focus()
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
function splash(boot){
 const el=$('#splash')
 el.hidden=false
 el.querySelector('span').textContent=boot?'ИГРОВАЯ БИБЛИОТЕКА':'Нажмите любую кнопку'
 if(boot)setTimeout(()=>el.hidden=true,850)
}
setInterval(()=>{
 if(!Arcade.active()&&state?.prefs.idle&&!document.hidden&&!dialog.open&&!state.current&&Date.now()-activity>state.prefs.idle*60000)splash(false)
},5000)
function appearance(p){
 document.body.style.fontSize='clamp('+14*p.uiSize/100+'px,'+1.32*p.uiSize/100+'vw,32px)'
 document.body.classList.toggle('animated',p.animated)
 const movie=$('#movie')
 movie.hidden=!state.movie||state.current!=null||p.quality==='eco'||p.motion==='off'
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
 if(p.quality==='high'&&p.motion!=='off'&&!state.current&&!matchMedia('(prefers-reduced-motion:reduce)').matches){
  for(let i=0;i<45;i++){
   const dot=document.createElement('i')
   dot.style.cssText='left:'+Math.random()*100+'%;top:'+Math.random()*100+'%;opacity:'+Math.random()
   dust.append(dot)
  }
  frame=setInterval(()=>{if(!document.hidden)dust.style.transform='translateY('+Math.sin(Date.now()/4200)*5+'vh)'},1000/p.fps)
 }
 if(first){
  first=false
  if(p.boot)splash(true)
  setTimeout(async()=>{let m=await call('monitor');if(m?.free<2)error('Мало места на диске · '+m.free+' ГБ')},1700)
 }
}
function detail(g){
 const wall=$('#wall')
 const src=state.prefs.quality!=='eco'&&!state.current&&(g?.wall||(!$('#movie').hidden?'':state.background||g?.image))
 wall.style.backgroundImage=src?'url("'+src+'")':'none'
 wall.style.opacity=src?(g?.wall||state.background?'.87':'.38'):'0'
 wall.style.filter=g?.wall||state.background?'none':'blur(24px)'
 if(g){
  if(g.missing)$('p').textContent='Файл не найден · Измените путь через F2'
  else if(g.review)$('p').textContent='Проверьте команду запуска через F2'
  else if(g.description)$('p').textContent=g.description+'   ·   '+duration(g.seconds)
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

let scrollFrame
function scrollRail(x,y,moving){
 cancelAnimationFrame(scrollFrame)
 const left=rail.scrollLeft,top=rail.scrollTop
 const duration=state.prefs.motion==='fast'?155:305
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
 screen:'M3 4h18v13H3ZM8 21h8m-4-4v4',
 transfer:'M6 4v16m-4-4 4 4 4-4m8 4V4m-4 4 4-4 4 4',
 settings:'M9 5l1-2h4l1 2 4 2 2 3-1 2 1 3-2 3-4 1-1 2h-4l-1-2-4-1-2-3 1-3-1-2 2-3ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
 power:'M12 2v10M7 5a9 9 0 1 0 10 0',
 grid:'M3 3h7v7H3Zm11 0h7v7h-7ZM3 14h7v7H3Zm11 0h7v7h-7Z',
 row:'M2 5h8v14H2Zm12 0h8v14h-8Z',
 search:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0M15 15l6 6',
 pencil:'M4 16 16 4l4 4-12 12H4ZM13 7l4 4',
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
$('#find').append(icon('search'));$('#find').onclick=quickSearch
function noMatch(){return !items.length&&!!(query||filter||favorites)}
function hero(g){
 const empty=!items.length,filtered=noMatch(),actions=$('#hero')
 const shortcuts=$('#shortcuts')
 actions.textContent='';shortcuts.textContent=''
 const title=$('h1')
 title.title=g?.name||''
 const shelf=$('#shelf span')
 shelf.textContent=empty?'Быстрый доступ':(favorites?'Избранное':'Мои игры')+'  ·  '+items.length
 if(!g){
  $('small').textContent=filtered?'Библиотека':empty?'Первый запуск':'Библиотека'
  title.textContent=filtered?(favorites?'Нет избранных игр':'Игры не найдены'):empty?'Добро пожаловать':'Новая игра'
  $('p').textContent=filtered?(favorites?'Нажмите Y на карточке игры, чтобы добавить её сюда.':'Сбросьте фильтр или попробуйте другой запрос.'):empty?'Добавьте игру с компьютера или по ссылке.':'Выберите файл EXE или укажите адрес сайта.'
 }else{
  $('small').textContent=[g.platform||'ПК',g.category,g.fav?'★ Избранное':''].filter(Boolean).join('   /   ')
  if(g.kind==='web')$('p').textContent=g.review?'Проверьте ссылку через F2':g.domain+'   ·   '+(g.description||'Откроется в браузере')
  else if(g.builtin)$('p').textContent='Рекорд · '+g.best+'     /     '+duration(g.seconds)
  else if(!g.missing&&!g.review&&g.last&&!g.description)$('p').textContent=duration(g.seconds)+'   ·   Последний запуск '+new Date(g.last*1000).toLocaleDateString('ru')
 }
 const play=state.current?'К игре':filtered?'Все игры':g?(g.review||g.missing?'Изменить':g.kind==='web'?'Открыть сайт':'Играть'):'Добавить игру'
 const primary=actionButton(play,activate,state.current?'play':filtered?'row':g?(g.review||g.missing?'pencil':g.kind==='web'?'globe':'play'):'add','primary')
 if(empty)primary.classList.add('pointed')
 actions.append(primary)
 if(g){
  const fav=actionButton('',()=>update('fav',g.id),'star',g.fav?'marked':'')
  fav.title=g.fav?'Убрать из избранного':'В избранное';fav.setAttribute('aria-label',fav.title)
  const pencil=actionButton('',()=>edit(g),g.builtin?'bag':'pencil')
  pencil.title=g.builtin?'Магазин':'Изменить игру';pencil.setAttribute('aria-label',pencil.title)
  actions.append(fav,pencil)
 }else actions.append(actionButton(filtered?'Поиск':'Поиск в папке',filtered?quickSearch:scan,filtered?'search':'folder'))
 if(empty){
  const choices=[['Магазин',()=>Arcade.shop(),'bag'],['Эмуляторы',emulators,'pad'],['Геймпады',controls,'controls'],['Статистика',stats,'chart']]
  for(const [name,fn,id] of choices){
   const b=actionButton(name,fn,id)
   b.append(icon('arrow'));shortcuts.append(b)
  }
 }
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
 show('Оформление и запуск')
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
 cycle('Живые обложки','animated',[false,true])
 cycle('FPS в аркадах','showFps',[false,true])
 cycle('Количество копий','copies',[3,5,10,20])
 if(state.modern)cycle('Веб-игры в окне Edge','webApp',[false,true])
 else note('Сайты открываются системным браузером. Отдельное окно Edge доступно с Windows 10.')
 choice('Применить',()=>update('prefs',p),'primary').focus()
 choice('Выбрать фото профиля',()=>update('themeFile','photo'))
 choice('Обои библиотеки',()=>update('themeFile','background'))
 choice('Видеофон · WebM до 8 МБ',()=>update('themeFile','movie'))
 choice('Сбросить фото и обои',()=>update('themeFile','clear'))
 choice('Порядок карточек',arrange)
 choice('Назад',menu)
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
 show('Обслуживание · 0.14'+(state.safe?' · Безопасный режим':''))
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
 choice('Тест геймпада',controls)
 choice('Восстановить библиотеку',()=>confirmAction('Вернуть предыдущее состояние?','Заменит библиотеку и настройки всех профилей предыдущей копией.','Восстановить',()=>update('recover')))
 choice('Распаковать обновление из ZIP',()=>confirmAction('Установка рядом с NOVA','Используйте только доверенный архив. После проверки файлов закройте NOVA и откройте NOVA.cmd из новой папки.','Выбрать ZIP',async()=>{
  const result=await call('install')
  if(result){show('Готово');note(result);choice('Закрыть',closeDialog).focus()}
 }))
 choice('Назад',menu)
}
function padPrefs(slot){
 show('Геймпад '+(slot+1))
 const p=state.prefs,slots={...p.slots},v={dead:p.dead,rumble:p.rumble?35:0,...slots[slot]}
 for(const [k,text,steps] of [['dead','Мёртвая зона, %',[10,20,25,30,45,55,65]],['rumble','Вибрация, %',[0,15,35,60,100]]]){
  const b=button('',()=>b.cycle(1))
  b.cycle=d=>{v[k]=steps[(steps.indexOf(v[k])+steps.length+d)%steps.length];b.textContent=v[k]+'  ›'}
  b.cycle(0);line(text,b)
 }
 choice('Применить',()=>update('prefs',{...p,slots:{...slots,[slot]:v}}),'primary').focus()
 choice('Назад',controls)
}
