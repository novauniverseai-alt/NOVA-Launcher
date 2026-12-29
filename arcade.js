// Local games run in this page. The Python library owns prices and player records.
const Arcade=(()=>{
 const root=document.createElement('div')
 root.id='arcade';root.hidden=true;document.body.append(root)
 const meta={
  turbo:{'color': '#ffbe70', 'tag': 'ПРОРЫВ', 'blurb': 'Лавируй между машинами. Турбо позволяет пробить пробку.', 'help': '← →   Руль    A / Пробел   Турбо'},
  defender:{'color': '#78ebea', 'tag': 'ОБОРОНА', 'blurb': 'Прикрой базу от волн кораблей. Импульс очищает экран.', 'help': '← →   Полёт    A / Пробел   Импульс'},
  neon:{'color': '#ff8aae', 'tag': 'ДВА ИГРОКА', 'blurb': 'Защищайте свои ворота. Первый, кто забьёт пять мячей, побеждает.', 'help': 'W S   Первый    ↑ ↓   Второй'},
  bricks:{'color': '#a3afff', 'tag': 'РИКОШЕТ', 'blurb': 'Разбей цветную стену за три мяча. Край платформы меняет угол удара.', 'help': '← →   Платформа'},
  skyjump:{'color': '#ffbe70', 'tag': 'НА ВЫСОТЕ', 'blurb': 'Поддерживай высоту короткими прыжками и пролетай сквозь ворота.', 'help': '↑ / A / Пробел   Взлёт'},
  arena:{'color': '#78ebea', 'tag': 'ДВА ИГРОКА', 'blurb': 'Дуэль на острове. Перепрыгивай заряды и стреляй в ответ.', 'help': 'A D W + Пробел   /   ← → ↑ + Enter'},
  spark2:{'color': '#ff8aae', 'tag': 'СТРАЖИ ОСТРОВОВ', 'blurb': 'Четыре длинных маршрута. Прыгай на стража у каждого маяка, пока не исчезнут все сердца.', 'help': '← →   Бег    A / Пробел   Двойной прыжок'},
  fusion:{'color': '#a3afff', 'tag': '5 × 5', 'blurb': 'Сдвигай одинаковые плитки к одной стороне. Обойди преграду и собери 2048.', 'help': 'Стрелки   Сдвиг'},
  mines:{'color': '#ffbe70', 'tag': 'САПЁР', 'blurb': 'Открой все безопасные клетки. Числа показывают количество мин рядом.', 'help': 'Стрелки   Курсор    A   Открыть    X   Флаг'},
  cyber:{'color': '#78ebea', 'tag': 'БЕСКОНЕЧНЫЙ БЕГ', 'blurb': 'Перепрыгивай барьеры на ускоряющейся трассе. Береги второй прыжок!', 'help': '↑ / A / Пробел   Прыжок'},

  spark:{color:'#ffc76f',tag:'4 ОСТРОВА',blurb:'Проведи робота Искру через парящие острова. Собирай кристаллы, прыгай по дронам и доберись до маяка.',help:'← →   Бег      A / Пробел   Двойной прыжок'},
  coil:{color:'#68edbd',tag:'НА СКОРОСТЬ',blurb:'Собирай ягоды в мятном саду. Стены переносят на другую сторону. Берегись своего хвоста и камней!',help:'Стрелки или стик   Поворот      A / Пробел   Рывок'},
  prism:{color:'#d0a8ff',tag:'ЦВЕТНЫЕ КОМБО',blurb:'Меняй порядок кристаллов в падающей тройке. Соедини по стороне четыре одного цвета, чтобы запустить каскад.',help:'← →   Двигать     ↑ / A   Менять цвета     ↓   Быстрее     X / Пробел   Сброс'}
 }
 let view='',selected=0,pending=false,run=null,canvas,ctx,frame,previous,acc,paused=false,elapsed=0,record=0,hold='',keysDown=new Set(),menuIndex=0
 const covers={}
 const W=480,H=270
 const current=()=>state.catalog[selected]
 const owned=id=>state.games.find(g=>g.builtin&&g.id===id)
 function box(x,y,w,h,c){
  ctx.fillStyle=c;ctx.fillRect(Math.round(x),Math.round(y),Math.ceil(w),Math.ceil(h))
 }
 function circle(x,y,r,c){
  ctx.fillStyle=c;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill()
 }
 function label(text,x,y,size=10,c='#fff',align='left'){
  ctx.font='bold '+size+'px "Segoe UI",Arial,sans-serif';ctx.textAlign=align;ctx.fillStyle=c;ctx.fillText(text,x,y)
 }
 function sky(top,bottom){
  const g=ctx.createLinearGradient(0,0,0,H)
  g.addColorStop(0,top);g.addColorStop(1,bottom);box(0,0,W,H,g)
  for(let i=0;i<80;i++)box((i*73)%480,(i*i*13)%236,1+(i%2),1,'#ffffff55')
 }
 const palettes=[
  ['#4244ac','#feb68c','#fff1a8','#8563bb','#4e468d','#74f3bb'],
  ['#12618a','#85e7d9','#fff3d2','#448eac','#185277','#b7ff73'],
  ['#8d395e','#ffb570','#ffea8e','#b45258','#683650','#ffb45c'],
  ['#141847','#834aba','#fdd4ff','#603b96','#342872','#b995ff']
 ]
 function hills(level,scroll){
  const p=palettes[level]
  sky(p[0],p[1])
  for(let y=-39;y<=39;y++){
   const w=Math.round(Math.sqrt(39*39-y*y))
   if(y<12||y%6)box(342-w,95+y,2*w,1,p[2])
  }
  for(let i=0;i<9;i++){
   let x=((i*79-scroll*.09+600)%600)-65,y=40+(i*37)%93
   for(let j=0;j<5;j++)box(x+j*9,y-(j%3)*5,24,4+(j%3)*5,'#fff5e84a')
  }
  for(let k=0;k<2;k++){
   for(let x=0;x<W;x+=3){
    const t=x+scroll*(.13+k*.11)
    const y=160+k*48+Math.sin(t*.032+2*k)*21+Math.cos(t*.061)*11+Math.sin(t*.16)*3
    box(x,y,3,H-y,p[3+k])
   }
  }
 }
 function robot(x,y,s=1,face=1,step=0){
  ctx.save();ctx.translate(Math.round(x),Math.round(y));ctx.scale(face*s,s)
  box(-6,-9,10,6,'#0b2244');box(-4,-8,7,5,'#f6f4d7')
  box(-6,-4,4,4-step,'#172042');box(1,-4,4,3+step,'#172042')
  box(-11,-11,14,3,'#ff653d');box(-14,-11+step,5,3,'#ffad46');box(-17,-12+step,4,2,'#ff714a')
  box(-4,-21,2,5,'#1a2452');box(-5,-23,4,4,'#ffe473')
  box(-8,-17,15,7,'#2e9db9');box(-6,-19,12,10,'#fffde3');box(-7,-17,15,7,'#fffde3')
  box(-4,-17,12,7,'#16314c');box(-2,-16,2,4,'#71fff1');box(4,-16,2,4,'#71fff1')
  box(-8,-15,3,4,'#77ebe9');box(-8,-8,3,5,'#75efeb');box(4,-8,3,4,'#75efeb')
  ctx.restore()
 }
 function land(x,y,w,l){
  box(x,y,w,300,'#24234b');box(x,y,w,10,'#34767d')
  for(let i=0;i<w-6;i+=8){
   box(x+i,y+6,6,4+(i%7),i%3?'#32506e':'#404070')
   if(i%5)box(x+i,y+18+i%19,5,4,'#383361')
  }
  box(x,y,w,5,palettes[l][5]);box(x,y,w,2,'#fffbc7')
 }
 function gem(x,y,s=1){
  for(let j=-6;j<=6;j++){
   const a=Math.round((6-Math.abs(j))*.78)
   box(x-a*s,y+j*s,(a*2+1)*s,s,j<0?'#fff49d':'#ffb534')
  }
  box(x-2*s,y-2*s,2*s,3*s,'white')
 }
 function berry(x,y,s=1){
  circle(x,y,6*s,'#ff5a78');box(x-s,y-9*s,4*s,3*s,'#d2ff7d');box(x-3*s,y-3*s,2*s,2*s,'#fff')
 }
 function snakeDot(x,y,s,head){
  const r=6*s
  box(x-r,y-r+2*s,r*2,8*s,'#1ea798');box(x-r+2*s,y-r,8*s,12*s,'#1ea798')
  box(x-r,y-r+2*s,12*s,6*s,head?'#c1ff99':'#59eac0')
  box(x-r+2*s,y-r,8*s,10*s,head?'#c1ff99':'#59eac0')
  if(head){
   box(x-3*s,y-3*s,2*s,4*s,'#0c3345');box(x+2*s,y-3*s,2*s,4*s,'#0c3345')
   box(x-s,y+2*s,2*s,s,'#0c3345')
  }else box(x-2*s,y-3*s,3*s,2*s,'#ccffca')
 }
 const colors=['#ff779c','#50e7e3','#ffd063','#ad90ff']
 function jewel(x,y,size,n){
  const s=size/16
  ctx.save();ctx.translate(x,y);ctx.scale(s,s)
  box(1,3,14,11,colors[n]);box(3,1,10,14,colors[n]);box(3,1,10,2,'#ffffff7a')
  box(3,12,10,3,'#28185051')
  if(n===0)circle(8,8,3,'#70294d')
  if(n===1){box(7,4,2,8,'#116085');box(4,7,8,2,'#116085')}
  if(n===2){box(5,5,6,6,'#9c521d');box(7,7,2,2,colors[n])}
  if(n===3){box(7,4,2,7,'#443580');box(5,6,6,3,'#443580')}
  ctx.restore()
 }
 function art(id){
  if(covers[id])return covers[id]
  const c=document.createElement('canvas');c.width=W;c.height=H
  ctx=c.getContext('2d')
  if(!['spark','coil','prism'].includes(id)){
   const demo=factories[id]()
   if(id==='skyjump'||id==='mines')demo.press('ok')
   if(id==='arena'){demo.press('ok');demo.press('fire2')}
   for(let i=0;i<(id==='arena'?23:35)&&!demo.done;i++)demo.step(1/60)
   demo.draw()
  }else if(id==='spark'){
   hills(0,0);land(0,209,157,0);land(316,185,170,0)
   for(let i=0;i<3;i++)gem(298+i*50,130-24*Math.sin(i*1.5),2)
   robot(211,195,6,1,1)
  }else if(id==='coil'){
   sky('#084454','#199881')
   for(let i=0;i<90;i++)box(i*37%480,i*i%270,7,7,'#99ffcf22')
   const path=[[0,190],[44,190],[88,190],[132,190],[132,148],[132,106],[174,106],[216,106],[216,148],[216,190],[258,190],[300,190],[300,148],[300,106],[300,64]]
   for(const [x,y] of path)snakeDot(x,y,4,false)
   snakeDot(300,64,6,true);berry(395,66,4);berry(65,88,3)
  }else{
   sky('#311463','#8e59ce')
   for(let i=0;i<10;i++)for(let j=0;j<[2,3,1,2,1,1,2,2,3,4][i];j++)jewel(i*48,224-j*48,48,(i+j*3)%4)
   for(let i=0;i<3;i++)jewel(197,12+55*i,55,[1,0,2][i])
   for(let i=0;i<9;i++)box(150+i*18,35+(i*43)%145,4,4,'#fff7')
  }
  return covers[id]=c.toDataURL()
 }
 function enrich(s){
  for(const g of s.games)if(g.builtin)g.image=art(g.id)
 }
 function shop(id){
  if(!state||pending||run)return
  if(state.current)return error('Сначала закройте запущенную игру')
  closeDialog();wake();clearTimeout(rememberTimer)
  if(id)selected=Math.max(0,state.catalog.findIndex(g=>g.id===id))
  view='shop';root.hidden=false;root.className='storefront'+(state.prefs.animated?' animatedShop':'')
  root.innerHTML='<div class="shopbar"><button class="shut">‹ Библиотека</button><b>✦ NOVA <em>АРКАДА</em></b><strong class="wallet"></strong></div><div class="shopintro"><div><small>ВСТРОЕННЫЕ ИГРЫ</small><h2>Магазин игр</h2></div><span>Монеты NOVA · без реальных платежей</span></div><div class="goods"></div><div class="offer"></div>'
  root.querySelector('.shut').onclick=leave
  root.querySelector('.wallet').textContent='◆  '+state.credits
  state.catalog.forEach((g,i)=>{
   const b=button('',()=>{if(i===selected)details();else choose(i)},'product')
   const img=document.createElement('img');img.src=art(g.id)
   const name=document.createElement('b');name.textContent=g.name
   const info=document.createElement('span');info.textContent=g.genre
   const price=document.createElement('i');price.textContent=owned(g.id)?'✓ В библиотеке':state.owned?.[g.id]?'Вернуть':g.price?'◆ '+g.price:'Бесплатно'
   b.style.setProperty('--tone',meta[g.id].color);b.append(img,name,info,price)
   root.querySelector('.goods').append(b)
  })
  choose(selected)
 }
 function choose(i){
  selected=(i+state.catalog.length)%state.catalog.length
  const g=current(),m=meta[g.id]
  const list=root.querySelectorAll('.product')
  const first=Math.max(0,Math.min(selected-1,list.length-3))
  list.forEach((b,j)=>{b.hidden=j<first||j>=first+3;b.classList.toggle('picked',j===selected)})
  const intro=root.querySelector('.shopintro span')
  intro.textContent=''
  const feature=state.catalog[3+Math.floor(Date.now()/86400000)%10]
  intro.append(button('★   '+feature.name,()=>shop(feature.id),'featured'),button('♥  '+(state.wish||[]).length,wishlist),button('‹',()=>choose(selected-1)), '  '+(selected+1)+' / '+list.length+'  ',button('›',()=>choose(selected+1)))
  list[selected].focus()
  const offer=root.querySelector('.offer')
  offer.innerHTML='<div><small></small><p></p></div>'
  offer.querySelector('small').textContent=(state.wish?.includes(g.id)?'♥  ':'')+m.tag;offer.querySelector('small').style.color=m.color
  offer.querySelector('p').textContent=m.blurb
  offer.append(button(owned(g.id)?'Играть':state.owned?.[g.id]?'Вернуть':g.price?'Купить за '+g.price+' ◆':'Забрать бесплатно',details,'primary'),button('Об игре · '+padHint('edit','X'),infoPage))
 }
 function wishlist(){
  view='confirm'
  const box=document.createElement('div'),p=document.createElement('div')
  box.className='receipt';p.className='wishes'
  p.innerHTML='<h2>Список желаний</h2><p>Откройте «Об игре» и нажмите «Хочу ♥».</p>'
  const back=button('Назад',()=>shop())
  for(const g of state.catalog.filter(g=>state.wish?.includes(g.id)))p.append(button(g.name,()=>shop(g.id)))
  p.append(back);box.append(p);root.append(box);back.focus()
 }
 async function storeOp(op){
  const id=current().id,r=await call(op,id)
  if(r){state=r;enrich(state);shop(id)}
 }
 function infoPage(){
  view='confirm'
  const g=current(),m=meta[g.id],box=document.createElement('div'),p=document.createElement('div')
  box.className='receipt';p.className='moreInfo'
  const title=document.createElement('h2'),img=document.createElement('img'),help=document.createElement('p'),scores=document.createElement('p')
  title.textContent=g.name
  const c=document.createElement('canvas');c.width=W;c.height=H;ctx=c.getContext('2d')
  factories[g.id]().draw();img.src=c.toDataURL()
  help.textContent=gameHelp(m.help)
  scores.textContent=(state.leaders?.[g.id]||[]).map(([n,s])=>n+' · '+s).join('   /   ')||'Пока нет рекордов'
  const back=button('Назад',()=>shop())
  p.append(title,img,help,scores,back,button(state.wish?.includes(g.id)?'Убрать ♥':'Хочу ♥',()=>storeOp('wish')))
  if(owned(g.id))p.append(button('Скрыть из библиотеки',()=>storeOp('removeArcade')))
  box.append(p);root.append(box);back.focus()
 }
 function details(){
  const g=current()
  if(owned(g.id))return start(g.id)
  if(state.owned?.[g.id])return buy()
  view='confirm'
  const box=document.createElement('div');box.className='receipt'
  const panel=document.createElement('div')
  const title=document.createElement('h2');title.textContent=g.name
  const desc=document.createElement('p')
  if(g.price>state.credits){
   desc.textContent='Не хватает монет. Получите 10 ◆ за первый положительный результат в каждой новой аркаде, например в Minefield.'
   const back=button('Понятно',()=>shop(),'primary')
   panel.append(title,desc,back);box.append(panel);root.append(box);back.focus();return
  }
  desc.textContent=g.price?'Потратить '+g.price+' монет NOVA? Останется '+(state.credits-g.price)+' ◆.':'Добавить бесплатно в библиотеку?'
  const yes=button(g.price?'Купить':'Добавить',buy,'primary')
  panel.append(title,desc,button('Отмена',()=>shop()),yes);box.append(panel);root.append(box);yes.focus()
 }
 async function buy(){
  if(pending)return
  const id=current().id
  pending=true
  const reply=await call('buy',id)
  pending=false
  if(reply){state=reply;enrich(state)}
  shop(id)
 }
 function leave(){
  root.hidden=true;root.textContent='';view='';wake()
  filter='';query='';favorites=false;render(current().id)
 }
 function coil(){
  let body=[[8,6],[7,6],[6,6],[5,6]],d='right',queue=[],rocks=[],timer=0,boost=0
  const vec={left:[-1,0],right:[1,0],up:[0,-1],down:[0,1]}
  const same=(a,b)=>a[0]===b[0]&&a[1]===b[1]
  function free(){
   const cells=[]
   for(let i=0;i<26;i++)for(let j=0;j<13;j++)if(!body.concat(rocks).some(c=>same([i,j],c)))cells.push([i,j])
   return cells[Math.floor(Math.random()*cells.length)]
  }
  let fruit=[15,6]
  return {score:0,
   press(k){
    if(k==='ok')boost=.55
    if(!vec[k]||queue.length>=2)return
    const prev=queue[queue.length-1]||d
    if(vec[k][0]!==vec[prev][0]&&vec[k][1]!==vec[prev][1])queue.push(k)
   },
   step(dt){
    boost-=dt;timer+=dt*(boost>0?1.9:1)
    if(timer<Math.max(.085,.17-this.score*.00032))return
    timer=0;d=queue.shift()||d
    const head=[(body[0][0]+vec[d][0]+26)%26,(body[0][1]+vec[d][1]+13)%13]
    const eat=same(head,fruit)
    if(!eat)body.pop()
    if(body.concat(rocks).some(c=>same(c,head))){this.done='Столкновение';return}
    body.unshift(head)
    if(eat){
     this.score+=10;sound('ok')
     if(this.score%40===0&&rocks.length<14){
      const stone=free()
      if(stone&&Math.abs(head[0]-stone[0])+Math.abs(head[1]-stone[1])>3)rocks.push(stone)
     }
     fruit=free()
     if(!fruit)this.done='Сад собран!'
    }
   },
   draw(){
    sky('#092b3b','#064c4a')
    for(let i=0;i<26;i++)for(let j=0;j<13;j++)box(32+i*16,40+j*16,16,16,(i+j)%2?'#12424a':'#13484e')
    for(const [x,y] of rocks){box(33+x*16,41+y*16,14,14,'#697087');box(34+x*16,42+y*16,9,3,'#adc0c6')}
    if(fruit)berry(40+fruit[0]*16,48+fruit[1]*16)
    body.forEach(([x,y],i)=>snakeDot(40+x*16,48+y*16,1.26,!i))
   }}
 }
 function prism(){
  const board=Array.from({length:13},()=>Array(8).fill(-1))
  const roll=()=>Array.from({length:3},()=>Math.floor(Math.random()*4))
  let x=3,y=0,stack=roll(),next=roll(),timer=0,repeat=0,combo=0,flash=0,turns=0
  function fits(a,b){return a>=0&&a<8&&b+2<13&&stack.every((_,i)=>board[b+i][a]===-1)}
  function clear(){
   const seen=new Set(),remove=[]
   for(let i=0;i<104;i++){
    const c=board[Math.floor(i/8)][i%8]
    if(c<0||seen.has(i))continue
    const group=[i];seen.add(i)
    for(const z of group){
     const row=Math.floor(z/8),col=z%8
     for(const [a,b] of [[col-1,row],[col+1,row],[col,row-1],[col,row+1]]){
      const k=b*8+a
      if(board[b]?.[a]===c&&!seen.has(k)){group.push(k);seen.add(k)}
     }
    }
    if(group.length>=4)remove.push(...group)
   }
   for(const z of remove)board[Math.floor(z/8)][z%8]=-1
   for(let a=0;a<8;a++){
    const col=board.map(r=>r[a]).filter(n=>n>=0)
    for(let j=12;j>=0;j--)board[j][a]=col.length?col.pop():-1
   }
   return remove.length
  }
  function lock(game){
   stack.forEach((n,i)=>board[y+i][x]=n);turns++
   let points=0,n=clear(),chain=0
   while(n){points+=n*10*++chain;n=clear()}
   if(points){combo=chain;flash=1.2;sound('ok')}
   game.score+=points+3
   x=3;y=0;stack=next;next=roll();timer=0
   if(!fits(x,y))game.done='Башня заполнена'
  }
  return {score:0,
   press(k){
    if(k==='ok'||k==='up')stack.unshift(stack.pop())
    if(k==='edit'){while(fits(x,y+1))y++;lock(this)}
    if(k==='left'||k==='right'){
     const a=x+(k==='left'?-1:1);if(fits(a,y))x=a;repeat=.22
    }
   },
   step(dt){
    repeat-=dt;flash-=dt
    if(repeat<=0&&(held('left')||held('right'))){this.press(held('left')?'left':'right');repeat=.105}
    timer+=dt
    if(timer>(held('down') ? .055 : Math.max(.16,.62-turns*.008))){
     if(fits(x,y+1))y++;else lock(this)
     timer=0
    }
   },
   draw(){
    sky('#191333','#482b69')
    box(162,32,144,229,'#9385c7');box(165,35,138,223,'#100e29')
    const draw=(a,b,n)=>jewel(166+a*17,36+b*17,17,n)
    board.forEach((row,j)=>row.forEach((n,i)=>{if(n>=0)draw(i,j,n);else box(173+i*17,43+j*17,2,2,'#383158')}))
    let bottom=y;while(fits(x,bottom+1))bottom++
    ctx.globalAlpha=.24;stack.forEach((n,i)=>draw(x,bottom+i,n));ctx.globalAlpha=1
    stack.forEach((n,i)=>draw(x,y+i,n))
    label('ДАЛЬШЕ',349,69,10,'#e5caff');next.forEach((n,i)=>jewel(359,80+i*24,24,n))
    label('4 ВМЕСТЕ',32,101,13,'#e8c9ff')
    for(let i=0;i<4;i++)jewel(35+i%2*20,114+Math.floor(i/2)*20,20,1)
    if(flash>0)label('КОМБО ×'+combo,338,202,14,'#ffe685')
   }}
 }
 function spark(sequel=false){
  let level=0,x,y,vx,vy,ground,jumps,buffer,invincible,camera,t=0,lives=3,spawn=0
  let platforms,stars,bots,end
  function reset(){
   x=platforms[spawn][0]+28;y=platforms[spawn][1];vx=vy=buffer=0;ground=true;jumps=2;invincible=1.2
  }
  function load(){
   const heights=[[210,178,150,195,172,128,167,192],[193,155,206,149,119,171,132,188,142],[205,150,117,178,132,193,134,99,155,201],[200,157,105,178,126,180,118,167,106,145,191]][level]
   if(sequel)heights.push(153,119,180,139,190,144,196)
   let pos=0
   platforms=heights.map((h,i)=>{
    const width=i===0||i===heights.length-1?170:i%3===1?118:83
    const p=[pos,h,width];pos+=width+42+level*6+(i%2)*16
    return p
   })
   const last=platforms[platforms.length-1]
   end=last[0]+last[2]-42
   stars=[];bots=[]
   platforms.forEach(([a,b,w],i)=>{
    if(i)for(let j=0;j<3;j++)stars.push({x:a+w/2-20+j*20,y:b-41-(j===1?12:0)})
    if(i>0&&i<platforms.length-1&&(i%3===1||level>1&&i%3===2))bots.push({a,b,w,x:a+w/2})
   })
   if(sequel)bots.push({a:last[0],b:last[1],w:last[2],x:last[0]+85,hp:level+2})
   spawn=0;camera=0;reset()
  }
  load()
  return {score:0,
   press(k){if(k==='ok'||k==='up')buffer=.14},
   step(dt){
    t+=dt;invincible-=dt;buffer-=dt
    const move=Number(held('right'))-Number(held('left'))
    vx+=(move*144-vx)*Math.min(1,dt*19)
    if(buffer>0&&jumps){vy=-288;jumps--;buffer=0;ground=false;sound('left')}
    const before=y
    x=Math.max(8,Math.min(end+10,x+vx*dt));vy=Math.min(420,vy+695*dt);y+=vy*dt
    ground=false
    platforms.forEach(([a,b,w],i)=>{
     if(x+6>a&&x-6<a+w&&before<=b&&y>=b&&vy>=0){
      ground=true;y=b;vy=0;jumps=2
      if(i===Math.floor(platforms.length/2))spawn=i
     }
    })
    for(const star of stars)if(!star.got&&Math.hypot(x-star.x,y-11-star.y)<18){
     star.got=true;this.score+=10;sound('ok')
    }
    let hurt=y>H+30
    for(const bot of bots){
     bot.x=bot.a+bot.w/2+Math.sin(t*2+bot.a)*(bot.w/2-14)
     if(bot.dead||Math.abs(x-bot.x)>14||y<bot.b-15||y-17>bot.b)continue
     if(vy>=0&&before<=bot.b-10){bot.dead=!bot.hp||!--bot.hp;vy=-224;jumps=1;this.score+=25;sound('ok')}
     else if(invincible<=0)hurt=true
    }
    if(hurt){
     lives--;sound('back')
     if(!lives){this.done='Искра погасла';return}
     reset()
    }
    camera=Math.max(0,Math.min(x-145,end+42-W))
    if(x>=end-10&&ground&&!bots.some(b=>b.hp)){
     this.score+=100
     if(level===3)this.done='Все маяки зажжены!'
     else{level++;lives=Math.min(3,lives+1);load()}
    }
   },
   draw(){
    hills(level,camera)
    ctx.save();ctx.translate(-Math.round(camera),Math.max(0,Math.round(56-y)))
    platforms.forEach(([a,b,w],i)=>{
     if(a>camera+W||a+w<camera)return
     land(a,b,w,level)
     for(let j=0;j<4;j++){
      box(a+10+j*6,b-5-j%2*3,2,6,'#48b284')
      if(j%2)box(a+9+j*6,b-9,4,3,'#fff094')
     }
     if(i===Math.floor(platforms.length/2)){
      box(a+20,b-48,2,48,'#f1e7ff');box(a+22,b-48,20,12,spawn?'#4dffac':'#eb5284')
     }
     if(i===platforms.length-1){
      box(end-9,b-61,18,61,'#30285c');box(end-7,b-56,11,56,'#f9ddba')
      box(end-13,b-75,26,16,'#28244d');box(end-10,b-72,20,10,'#ffdb61')
      for(let k=0;k<13;k++)box(end-k,b-87+k,k*2+1,1,'#ef6044')
      circle(end,b-68,22,'#fff78355')
     }
    })
    for(const s of stars)if(!s.got&&s.x>=camera-6&&s.x<=camera+W+6)gem(s.x,s.y+Math.sin(t*4+s.x)*2)
    for(const b of bots)if(!b.dead){
     if(b.hp)label("♥".repeat(b.hp),b.x,b.b-22,10,"#fff","center")
     box(b.x-9,b.b-13,18,11,'#442044');box(b.x-7,b.b-16,14,9,'#fa517b')
     box(b.x-5,b.b-11,3,3,'#fff4a6');box(b.x+2,b.b-11,3,3,'#fff4a6')
     box(b.x-7,b.b-3,4,3,'#231d45');box(b.x+3,b.b-3,4,3,'#231d45')
    }
    if(invincible>.1&&lives<3)circle(x,y-11,17,'#ffffff45')
    robot(x,y,1,vx<-2?-1:1,ground&&Math.abs(vx)>6?Math.floor(t*11)%2:0)
    ctx.restore()
    label('ОСТРОВ '+(level+1)+' / 4    '+ '♥'.repeat(lives),240,18,11,'#fff5af','center')
   }}
 }
 // Additional games share the fixed 60 Hz simulation and pixel renderer.
 const limit=(v,a,b)=>Math.max(a,Math.min(b,v))
 const rand=(a,b)=>a+Math.random()*(b-a)
 const axis=(a,b)=>Number(held(b))-Number(held(a))
 function car(x,y,c){
  for(const dx of [-10,6])for(const dy of [-12,6])box(x+dx,y+dy,4,8,'#0d1631')
  box(x-8,y-15,16,30,c);box(x-6,y-17,12,31,c)
  box(x-6,y-9,12,8,'#133257');box(x-6,y+5,12,5,'#20315a')
  box(x-2,y-15,4,30,'#ffffff59')
  for(const dx of [-7,4])box(x+dx,y-14,3,3,'#fff6ad')
 }
 function turbo(){
  let x=240,t=0,traffic=[],cool=0,nitro=0
  return {score:0,press(a){if(a==='ok'&&cool<=0){nitro=1.3;cool=5}},
   step(dt){
    cool-=dt;nitro-=dt
    const speed=(nitro>0?320:138)+Math.min(100,this.score/8)
    x=limit(x+axis('left','right')*200*dt,150,330);t+=dt*speed
    if(!traffic.length||traffic[traffic.length-1].y>90){
     let lane=Math.floor(rand(0,5))
     traffic.push({x:160+lane*40,y:-20,c:colors[lane%4]})
    }
    for(const p of traffic){
     p.y+=dt*speed
     if(Math.abs(x-p.x)<18&&Math.abs(214-p.y)<30){
      if(nitro>0){p.y=310;this.score+=20}else this.done='Столкновение'
     }
    }
    traffic=traffic.filter(p=>{if(p.y<300)return true;this.score+=10;return false})
   },
   draw(){
    sky('#114060','#28685f')
    box(132,0,216,H,'#cfcbe6');box(138,0,204,H,'#302d49')
    for(let y=t%40-40;y<H;y+=40){
     for(let i=1;i<5;i++)box(139+i*40,y,2,18,'#d9d6e7')
     for(const a of [132,342])box(a,y,6,20,'#f25979')
     for(const a of [100,380]){circle(a,y,13,'#083547');circle(a-2,y-4,9,'#44bc92')}
    }
    for(const p of traffic)car(p.x,p.y,p.c)
    if(nitro>0){circle(x,214,22,'#5effdd66');box(x-4,227,8,33,'#7efffc')}
    car(x,214,'#feca4e')
    label(cool<=0?'ТУРБО':Math.ceil(cool)+' с',25,205,12)
   }}
 }
 function defender(){
  let x=240,t=0,shots=[],enemies=[],next=0,fire=0,life=3,pulse=0
  return {score:0,press(k){if(k==='ok'&&pulse<=0){pulse=6;this.score+=enemies.length*4;enemies=[]}},
   step(dt){
    t+=dt;fire-=dt;next-=dt;pulse-=dt;x=limit(x+axis('left','right')*240*dt,15,465)
    if(fire<=0){fire=.19;shots.push({x,y:225})}
    if(next<=0){next=Math.max(.32,.89-t*.009);enemies.push({x:rand(20,460),y:8,v:rand(42,70)+t*.65})}
    for(const b of shots)b.y-=325*dt
    for(const e of enemies){
     e.y+=e.v*dt
     const hit=shots.find(b=>!b.used&&Math.hypot(b.x-e.x,b.y-e.y)<14)
     if(hit){hit.used=true;e.dead=true;this.score+=10}
     else if(e.y>245||Math.hypot(e.x-x,e.y-230)<17){life--;e.dead=true;if(life<=0)this.done='База потеряна'}
    }
    enemies=enemies.filter(e=>!e.dead);shots=shots.filter(b=>!b.used&&b.y>0)
   },
   draw(){
    sky('#080b2e','#412761')
    circle(360,118,64,'#7150a14d')
    for(let i=0;i<64;i++)box(i*71%480,(i*i+t*50)%270,1,3,'#a8bbff')
    for(const e of enemies){circle(e.x,e.y,10,'#f67795');box(e.x-13,e.y,26,4,'#fbb04d');box(e.x-5,e.y-4,10,3,'#371338')}
    for(const b of shots)box(b.x-1,b.y,3,8,'#ffff9f')
    for(let i=0;i<17;i++)box(x-i*.8,216+i,1+i*1.6,1,i%5?'#70edff':'#ffffff')
    box(x-3,234,6,8,'#ffac68')
    label('♥'.repeat(Math.max(0,life))+'   '+(pulse<=0?'ИМПУЛЬС':Math.ceil(pulse)+' с'),240,18,11,'#ffbfdf','center')
   }}
 }
 function neon(){
  let y=[135,135],points=[0,0],x=240,b=135,vx=143,vy=83
  return {score:0,press(){},
   step(dt){
    for(let i=0;i<2;i++)y[i]=limit(y[i]+twoAxis(i,'up','down')*210*dt,55,238)
    x+=vx*dt;b+=vy*dt
    if(b<32||b>263){vy*=-1;b=limit(b,32,263)}
    const i=vx<0?0:1
    if((i?x>=447&&x<=454:x<=33&&x>=26)&&Math.abs(b-y[i])<31){
     vx=-vx*1.055;vy=(b-y[i])*6;vx=limit(vx,-325,325);sound('left')
    }
    if(x<0||x>480){
     const winner=x<0?1:0
     points[winner]++;this.score=Math.max(...points)*10
     if(points[winner]===5)this.done='Победил игрок '+(winner+1)
     x=240;b=140;vx=winner?-143:143;vy=rand(-90,90)
    }
   },
   draw(){
    sky('#281349','#110f31')
    for(let z=30;z<270;z+=13)box(239,z,2,7,'#ffffff55')
    for(let i=0;i<2;i++){box(i?452:20,y[i]-26,8,52,colors[i]);label(points[i],i?290:190,63,27,colors[i],'center')}
    circle(x,b,10,'#fff3');circle(x,b,5,'#fff')
   }}
 }
 function bricks(){
  let x=240,y=194,vx=98,vy=-152,p=240,hp=3
  const cells=Array.from({length:50},(_,i)=>({x:36+i%10*41,y:42+Math.floor(i/10)*17,n:i%4}))
  return {score:0,press(){},
   step(dt){
    p=limit(p+axis('left','right')*295*dt,43,437)
    x+=vx*dt;y+=vy*dt
    if(x<8||x>472){vx*=-1;x=limit(x,8,472)}
    if(y<30){y=30;vy=Math.abs(vy)}
    if(y>=231&&y<240&&vy>0&&Math.abs(x-p)<43){vx=(x-p)*5;vy=-174}
    if(y>275){if(!--hp)this.done='Шары закончились';x=p;y=208;vy=-150;vx=75}
    const hit=cells.findIndex(c=>x>c.x-4&&x<c.x+41&&y>c.y-4&&y<c.y+17)
    if(hit>=0){cells.splice(hit,1);vy*=-1;this.score+=10;sound('ok');if(!cells.length)this.done='Поле очищено!'}
   },
   draw(){
    sky('#271439','#0e2051')
    for(const c of cells){box(c.x,c.y,37,13,colors[c.n]);box(c.x,c.y,37,3,'#ffffff66')}
    box(p-39,236,78,7,'#72ffe3');circle(x,y,5,'white')
    label('● '.repeat(hp),240,17,10,'#ffb784','center')
   }}
 }
 function chase(fly){
  let y=fly?140:217,v=0,t=0,objects=[],next=.25,extra=1,waiting=fly
  return {score:0,press(k){if(k==='ok'||k==='up'){
   if(fly){waiting=false;v=-153}
   else if(y>=217||extra){if(y<217)extra--;v=-260}
  }},
   step(dt){
    if(waiting)return
    t+=dt;next-=dt;v+=dt*(fly?382:640);y+=v*dt
    if(fly){if(y>270||y<20)this.done='За границей неба'}
    else if(y>217){y=217;v=0;extra=1}
    if(next<=0){objects.push({x:500,y:fly?rand(79,208):rand(162,198)});next=fly?1.48:rand(1.1,1.6)}
    for(const ob of objects){
     ob.x-=dt*(fly?123:169+Math.min(128,t*3))
     if(ob.x<104&&ob.x>61&&(fly?Math.abs(y-10-ob.y)>46:y>ob.y+2))this.done='Попробуйте ещё раз'
     if(!ob.passed&&ob.x<60){ob.passed=true;this.score+=10}
    }
    objects=objects.filter(o=>o.x>-40)
   },
   draw(){
    hills(fly?1:3,t*120)
    if(waiting)label('A  /  ПРОБЕЛ',240,165,14,'#fff','center')
    if(!fly)land(0,217,480,3)
    for(const o of objects){
     if(fly){box(o.x,0,29,o.y-56,'#28467c');box(o.x,o.y+56,29,270,'#28467c');gem(o.x+14,o.y)}
     else{box(o.x,o.y,29,217-o.y,'#d14265');box(o.x,o.y,29,4,'#ffb694')}
    }
    if(fly){circle(95,y-10,9,'#ffd68c');box(81,y-11+4*Math.sin(t*15),11,6,'#ff9173');box(98,y-13,3,3,'#291335');box(103,y-9,5,2,'#e85237')}
    else robot(95,y,1,1,Math.floor(12*t)%2)
   }}
 }
 function arena(){
  const fighters=[{x:96},{x:384}].map(f=>({...f,y:209,vy:0,hp:5,cool:0}))
  let shots=[]
  return {score:0,press(a){
   const i=a==='fire2'||a==='jump2'?1:0,p=fighters[i]
   if((a==='up'||a==='jump2')&&p.y===209)p.vy=-232
   if((a==='ok'||a==='fire2')&&p.cool<=0){p.cool=.43;shots.push({x:p.x,y:p.y-13,i,v:p.x<fighters[1-i].x?276:-276})}
  },step(dt){
   fighters.forEach((p,i)=>{
    p.x=limit(p.x+twoAxis(i,'left','right')*145*dt,15,465)
    p.vy+=dt*540;p.y=Math.min(209,p.y+p.vy*dt);p.cool-=dt
   })
   for(const b of shots){
    b.x+=b.v*dt
    const p=fighters[1-b.i]
    if(Math.abs(b.x-p.x)<13&&Math.abs(b.y-p.y+13)<15){
     b.dead=true;this.score+=10
     if(!--p.hp){this.done='Победил игрок '+(b.i+1);break}
    }
   }
   shots=shots.filter(b=>!b.dead&&b.x>0&&b.x<480)
  },draw(){
   hills(2,0);land(0,209,W,2)
   fighters.forEach((p,i)=>{
    robot(p.x,p.y,1.4,p.x<fighters[1-i].x?1:-1)
    label('♥'.repeat(p.hp),p.x,p.y-38,10,colors[i],'center')
    box(p.x-12,p.y-34,24,3,colors[i])
   })
   for(const b of shots)circle(b.x,b.y,5,colors[b.i])
  }}
 }
 function mines(){
  const board=Array.from({length:96},()=>({}));let x=5,y=4,armed=false
  function near(i){return board.map((_,k)=>k).filter(k=>k!==i&&Math.abs(i%12-k%12)<=1&&Math.abs(Math.floor(i/12)-Math.floor(k/12))<=1)}
  function uncover(i,game){
   const c=board[i]
   if(c.open||c.flag)return
   c.open=true
   if(c.bomb){game.done='Мина!';return}
   game.score+=5
   if(!c.count)near(i).forEach(k=>uncover(k,game))
   if(game.score===410)game.done='Обезврежено!'
  }
  return {score:0,step(){},press(a){
   x=limit(x+(a==='right')-(a==='left'),0,11);y=limit(y+(a==='down')-(a==='up'),0,7)
   const i=y*12+x
   if(a==='edit'&&!board[i].open)board[i].flag=!board[i].flag
   if(a!=='ok'||board[i].flag)return
   if(!armed){
    const choices=near(i).concat(i)
    const pool=board.map((_,k)=>k).filter(k=>!choices.includes(k))
    for(let n=0;n<14;n++)board[pool.splice(Math.floor(Math.random()*pool.length),1)[0]].bomb=true
    board.forEach((c,k)=>c.count=near(k).filter(j=>board[j].bomb).length);armed=true
   }
   uncover(i,this)
  },draw(){
   sky('#10364d','#122042')
   label('14 МИН',240,19,11,'#ffbd93','center')
   board.forEach((c,i)=>{
    const a=72+i%12*28,b=34+Math.floor(i/12)*28
    if(i===x+y*12)box(a-2,b-2,29,29,'#fff')
    box(a,b,25,25,c.open?'#152735':'#397b97')
    if(c.bomb&&this.done)circle(a+12,b+12,7,colors[0])
    else if(c.flag)label('⚑',a+12,b+18,16,colors[2],'center')
    else if(c.open&&c.count)label(c.count,a+12,b+18,16,colors[(c.count+1)%4],'center')
   })
  }}
 }
 function fusion(){
  let cells=Array(25).fill(0);cells[12]=-1
  function spawn(){
   const open=cells.map((v,i)=>v===0?i:-1).filter(i=>i>=0)
   if(open.length)cells[open[Math.floor(Math.random()*open.length)]]=Math.random()<.15?4:2
  }
  spawn();spawn();spawn()
  function shift(a){
   const out=cells.slice();let score=0
   for(let r=0;r<5;r++){
    const line=Array.from({length:5},(_,i)=>['left','right'].includes(a)?5*r+i:5*i+r)
    if(['right','down'].includes(a))line.reverse()
    for(const part of line.includes(12)?[line.slice(0,2),line.slice(3)]:[line]){
     const nums=part.map(i=>cells[i]).filter(Boolean)
     for(let j=0;j<nums.length-1;j++)if(nums[j]===nums[j+1]){nums[j]*=2;score+=nums[j];nums.splice(j+1,1)}
     part.forEach((i,j)=>out[i]=nums[j]||0)
    }
   }
   return {out,score,changed:out.some((v,i)=>v!==cells[i])}
  }
  const dirs=['left','right','up','down']
  return {score:0,step(){},press(a){
   if(!dirs.includes(a))return
   const m=shift(a)
   if(!m.changed)return
   cells=m.out;this.score+=m.score;spawn()
   if(cells.includes(2048))this.done='Цель достигнута!'
   else if(!dirs.some(k=>shift(k).changed))this.done='Нет ходов'
  },draw(){
   sky('#272052','#503279')
   cells.forEach((v,i)=>{
    const x=129+i%5*45,y=35+Math.floor(i/5)*45
    box(x,y,42,42,v>0?colors[Math.log2(v)%4]:'#201934')
    if(v)label(v<0?'×':v,x+21,y+26,v>=1000?14:18,v<0?'#998ab6':'#1d203f','center')
   })
   label('ЦЕЛЬ  2048',240,19,10,'#ffde8f','center')
  }}
 }

 let hold2=''
 const duo=()=>run&&['arena','neon'].includes(current().id)
 const twoAxis=(i,a,b)=>i?Number(keysDown.has('2'+b)||hold2===b)-Number(keysDown.has('2'+a)||hold2===a):axis(a,b)
 function second(a){
  if(duo()&&!paused&&!pending&&['ok','up'].includes(a))run.press(a==='ok'?'fire2':'jump2')
 }
 const factories={spark,prism,coil,turbo,defender,neon,bricks,skyjump:()=>chase(true),arena,spark2:()=>spark(true),fusion,mines,cyber:()=>chase(false)}
 function held(k){return keysDown.has(k)||hold===k}
 function restart(){
  run=factories[current().id]();previous=0;acc=0;paused=false;hold=hold2='';keysDown.clear()
  root.querySelector('.pauseBox').hidden=true
  cancelAnimationFrame(frame)
  frame=requestAnimationFrame(tick)
 }
 async function start(id){
  if(pending||run)return
  pending=true
  const ok=await call('begin',id)
  pending=false
  if(!ok)return
  clearTimeout(rememberTimer);stopParticles()
  closeDialog();selected=state.catalog.findIndex(g=>g.id===id)
  record=owned(id).best;elapsed=0
  view='playing';root.className=state.prefs.arcadeMode==='above'?'machine floating':'machine'
  root.style.setProperty('--arcade-width',95*state.prefs.arcadeScale/100+'vw')
  root.style.setProperty('--arcade-height',138*state.prefs.arcadeScale/100+'vh');root.hidden=false
  root.innerHTML='<div class="cabinet"><div class="gamebar"><b></b><button>Пауза</button></div><div class="playfield"><canvas width="480" height="270"></canvas><div class="pauseBox" hidden></div></div><div class="commands"></div></div>'
  root.querySelector('.gamebar b').textContent=current().name
  root.querySelector('.gamebar button').onclick=()=>pause()
  root.querySelector('.commands').textContent=gameHelp(meta[id].help)+'     Esc / '+padHint('back','B')+'   Меню'
  canvas=root.querySelector('canvas');ctx=canvas.getContext('2d');ctx.imageSmoothingEnabled=false
  root.querySelector('.gamebar button').focus()
  restart()
 }
 function tick(time){
  if(!run||paused)return
  const dt=previous?Math.min(.08,(time-previous)/1000):0
  previous=time;acc+=dt
  const step=1/60
  while(acc>=step&&!run.done){run.step(step);elapsed+=step;acc-=step}
  record=Math.max(record,run.score)
  if(state.prefs.showFps&&dt&&time-(run.sample||0)>500){run.sample=time;root.querySelector('.gamebar b').textContent=current().name+' · '+Math.round(1/dt)+' FPS'}
  run.draw()
  box(8,6,105,18,'#0d0d24ac');box(352,6,120,18,'#0d0d24ac')
  label('ОЧКИ   '+run.score,15,19,10);label('РЕКОРД   '+record,465,19,10,'#fff','right')
  if(run.done)pause()
  else frame=requestAnimationFrame(tick)
 }
 function pause(){
  if(!run||paused)return
  record=Math.max(record,run.score)
  paused=true;cancelAnimationFrame(frame);keysDown.clear();hold=hold2=''
  const panel=root.querySelector('.pauseBox')
  panel.hidden=false;panel.innerHTML='<h2></h2><p></p>'
  panel.querySelector('h2').textContent=run.done||'Пауза'
  panel.querySelector('p').textContent='Очки   '+run.score+'   ·   Рекорд   '+record
  if(!run.done)panel.append(button('Продолжить',resume,'primary'))
  panel.append(button('Заново',restart,run.done?'primary':''),button('В библиотеку',finish))
  pickPause(0)
 }
 function pickPause(i){
  const list=root.querySelectorAll('.pauseBox button')
  menuIndex=(i+list.length)%list.length;list[menuIndex].focus()
 }
 function resume(){
  if(!run||run.done||!paused)return
  root.querySelector('.pauseBox').hidden=true;paused=false;previous=0;frame=requestAnimationFrame(tick)
 }
 async function finish(){
  if(pending||!run)return
  pending=true
  const result=await call('finish',{id:current().id,time:elapsed,score:record})
  pending=false
  if(!result)return
  const earned=result.credits-state.credits
  state=result;run=null;keysDown.clear();hold=hold2='';leave()
  if(earned>0)error('Первый рекорд   +'+earned+' ◆')
 }
 function direction(d,i=0){
  if(i&&duo()){if(d!==hold2)second(d);hold2=d;return}
  if(!run||pending)return
  if(d&&d!==hold)input(d)
  hold=d
 }
 function input(a){
  if(!view)return false
  if(pending)return true
  if(view==='shop'){
   if(['left','prev','up'].includes(a))choose(selected-1)
   if(['right','next','down'].includes(a))choose(selected+1)
   if(a==='back'||a==='menu')leave()
   if(a==='favorite')wishlist()
   if(a==='edit')infoPage()
   if(a==='ok')details()
  }else if(view==='confirm'){
   if(a==='back')shop()
   else if(a==='ok')document.activeElement.click()
   else if(['left','right','up','down'].includes(a)){
    const buttons=root.querySelectorAll('.receipt button')
    buttons[([...buttons].indexOf(document.activeElement)+buttons.length+(['left','up'].includes(a)?-1:1))%buttons.length].focus()
   }
  }else if(paused){
   if(['up','left'].includes(a))pickPause(menuIndex-1)
   if(['down','right'].includes(a))pickPause(menuIndex+1)
   if(a==='ok')root.querySelectorAll('.pauseBox button')[menuIndex].click()
   if(a==='back')run.done?finish():resume()
   if(a==='menu')finish()
  }else if(['back','menu','settings'].includes(a))pause()
  else run.press(a)
  return true
 }
 const keymap={ArrowLeft:'left',ArrowRight:'right',ArrowUp:'up',ArrowDown:'down',KeyA:'left',KeyD:'right',KeyW:'up',KeyS:'down',Escape:'back',Enter:'ok',KeyX:'edit',KeyY:'favorite',KeyP:'settings'}
 function keys(e){
  if(!view)return false
  if(e.altKey&&e.code==='F4')return false
  e.preventDefault()
  let a=keymap[e.code]
  if(e.code==='Space')a=run&&!paused&&current().id==='prism'?'edit':'ok'
  if(e.code==='Tab')a=e.shiftKey?'left':'right'
  if(duo()&&!paused&&(e.code.startsWith('Arrow')||e.code==='Enter')){
   if(!e.repeat){keysDown.add('2'+a);second(a)}
   return true
  }
  if(a&&!e.repeat){keysDown.add(a);input(a)}
  return true
 }
 document.addEventListener('keyup',e=>{if(!duo()||!e.code.startsWith('Arrow'))keysDown.delete(keymap[e.code]);if(e.code.startsWith('Arrow')||e.code==='Enter')keysDown.delete('2'+keymap[e.code])})
 window.addEventListener('blur',()=>{if(run)pause()})
 document.addEventListener('visibilitychange',()=>{if(document.hidden&&run)pause()})
 $('#store').onclick=()=>shop()
 return {shop,enrich,start,keys,input,direction,second,duo,active:()=>!!view}
})()
