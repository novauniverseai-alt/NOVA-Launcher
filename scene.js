function drawRetro(){
 const c=document.querySelector('canvas'),ctx=c.getContext('2d')
 let seed=41
 const rnd=()=> (seed=seed*16807%2147483647)/2147483647
 function rect(x,y,w,h,color){ctx.fillStyle=color;ctx.fillRect(Math.floor(x),Math.floor(y),Math.ceil(w),Math.ceil(h))}
 function gradient(y,h,...colors){
  let g=ctx.createLinearGradient(0,y,0,y+h)
  colors.forEach((v,i)=>g.addColorStop(i/(colors.length-1),v))
  rect(0,y,640,h,g)
 }
 gradient(0,198,'#111134','#332573','#7859cc','#ec86b3','#ffbc94')
 for(let i=0;i<270;i++){
  let x=rnd()*640,y=rnd()*130
  rect(x,y,1,1,'#ffefffa0')
  if(i%19===0){rect(x-1,y,3,1,'#fff9');rect(x,y-1,1,3,'#fff9')}
 }
 let glow=ctx.createRadialGradient(453,132,10,453,132,115)
 glow.addColorStop(0,'#ffb582');glow.addColorStop(1,'#ff759300')
 rect(0,0,640,220,glow)
 for(let y=-40;y<=40;y++){
  let x=Math.round(Math.sqrt(1600-y*y))
  if(y<10||y%6)rect(453-x,132+y,x*2,1,y<0?'#fff3c8':'#ffe0ac')
 }
 for(let i=0;i<38;i++){
  let x=rnd()*640,y=70+rnd()*96
  for(let j=0;j<10;j++)rect(x+rnd()*50,y-rnd()*6,4+rnd()*37,1+rnd()*2,'#ffbccc33')
 }
 function ridge(points,color,noise){
  let n=0
  for(let i=1;i<points.length;i++){
   let [x,a]=points[i-1], [end,b]=points[i]
   for(let j=x;j<end;j++){
    n=n*.89+(rnd()-.5)*noise
    rect(j,a+n+(b-a)*(j-x)/(end-x),1,360,color)
   }
  }
 }
 ridge([[0,110],[253,166],[310,128],[344,150],[365,142],[416,176],[449,161],[467,167],[530,124],[569,151],[640,104]],'#98549e',3)
 ridge([[0,80],[210,163],[275,142],[329,174],[359,158],[426,191],[480,172],[505,179],[579,127],[640,150]],'#623d93',2)
 ridge([[0,130],[253,165],[298,181],[341,174],[411,199],[480,193],[540,166],[575,174],[640,135]],'#392c74',1.6)
 gradient(196,135,'#c880bf','#674eaf','#29255f','#11112e')
 for(let i=0;i<1600;i++){
  let y=196+rnd()*107,x=rnd()*640
  rect(x,y,rnd()*15,1,Math.abs(x-448)<rnd()*49?'#ffcb9d99':'#39226644')
 }
 function pine(x,y,h,col){
  rect(x,y-h,2,h,col)
  for(let i=4;i<h*.86;i+=2){
   let a=i*(.11+rnd()*.15)
   rect(x-a,y-h+i,a*2+1,2,col)
  }
 }
 function coast(x,y,w,slope,color){
  for(let i=0;i<w;i++){
   let h=y+i*slope+Math.sin(i/20)*3+Math.max(0,42-(slope>0?w-i:i))*1.5
   rect(x+i,h,1,360,color)
   if(rnd()<.26)pine(x+i,h+3,5+rnd()*18,color)
  }
 }
 coast(0,124,388,.24,'#302360')
 coast(507,217,140,-.3,'#302360')
 coast(0,168,372,.24,'#18183f')
 coast(484,255,160,-.32,'#16153b')
 for(let i=0;i<37;i++)pine(548+rnd()*100,246,27+rnd()*95,'#11112d')
 for(let i=0;i<42;i++)pine(rnd()*212,242,26+rnd()*130,'#11112d')
 ridge([[0,184],[140,211],[330,274],[403,287],[530,253],[640,223]],'#0b0d24',2)
 for(let i=0;i<10;i++){
  let x=372+rnd()*37,y=109+rnd()*19
  rect(x,y,2,1,'#352358');rect(x+2,y+1,1,1,'#352358');rect(x+3,y,2,1,'#352358')
 }
 // Meteors, distant lights and a lighthouse on the headland.
 for(const [x,y,n] of [[365,81,42],[511,71,21],[257,105,18]]){
  for(let i=0;i<n;i++){
   ctx.globalAlpha=.84*(1-i/n)
   rect(x+i,y-i*.42,2,1,'#ffeed8')
  }
  ctx.globalAlpha=1
  rect(x-1,y,4,1,'white');rect(x,y-1,1,4,'white')
 }
 for(let i=0;i<100;i++){
  const x=300+rnd()*250,y=196-Math.max(0,Math.abs(x-441)-30)*.14-rnd()*5
  if(x<409||x>488)rect(x,y,1+rnd(),1,'#ffbb94')
 }
 ridge([[472,245],[501,211],[512,185],[539,181],[556,190],[576,181],[640,189]],'#191538',2)
 for(let i=0;i<65;i++)rect(508+rnd()*61,184+rnd()*32,2+rnd()*9,1+rnd()*3,'#332056')
 for(let i=0;i<11;i++)pine(548+rnd()*35,190,12+rnd()*31,'#191538')
 const x=528
 for(let i=0;i<50;i++){
  const w=5+Math.floor(i/11)
  rect(x-w,136+i,2*w+1,1,'#211a44')
  rect(x-w,136+i,w,1,i%22<10?'#ad4764':'#e69c95')
  rect(x-w,136+i,2,1,i%22<10?'#ff7d73':'#ffcf9d')
 }
 for(let i=0;i<3;i++)rect(x-3,144+i*13,2,5,'#4e2d57')
 rect(x-8,133,17,5,'#211634');rect(x-11,132,23,2,'#1d1232')
 rect(x-6,120,13,12,'#2e1c42');rect(x-5,122,10,9,'#ffb551')
 rect(x-3,123,5,7,'#fff7c6')
 for(let i=0;i<8;i++)rect(x-i-1,114+i,i*2+3,1,'#29153d')
 rect(x,104,1,12,'#29153d');rect(x-1,103,3,2,'#ffb494')
 let light=ctx.createRadialGradient(x,126,2,x,126,23)
 light.addColorStop(0,'#ffe798cc');light.addColorStop(1,'#ff846600')
 rect(x-25,101,50,50,light)
 rect(511,173,17,12,'#452041')
 for(let i=0;i<8;i++)rect(516-i,166+i,8+2*i,1,'#261736')
 rect(514,176,3,5,'#ffc680');rect(520,176,3,5,'#ffd68c')
 for(let i=0;i<32;i++)rect(498+rnd()*96,181+rnd()*34,1,1,'#ffb67e')
}
