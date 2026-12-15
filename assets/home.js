(function(){
  var el=document.getElementById('hd-data');if(!el)return;
  var D;try{D=JSON.parse(el.textContent||'{}')}catch(e){return}
  var root=document.querySelector('[data-hd-hero]');if(!root)return;
  var imgEl=root.querySelector('[data-hd-img]'),tEl=root.querySelector('[data-hd-title]'),
      dEl=root.querySelector('[data-hd-dek]'),mEl=root.querySelector('[data-hd-meta]'),
      lEl=root.querySelector('[data-hd-link]'),dateEl=root.querySelector('[data-hd-date]'),
      strip=document.querySelector('[data-hd-strip]');
  var en=document.documentElement.getAttribute('data-lang')==='en';
  function pad(n){return n<10?'0'+n:''+n}
  function key(d){return pad(d.getMonth()+1)+'-'+pad(d.getDate())}
  function dayIndex(d){return Math.floor((d-new Date(d.getFullYear(),0,0))/864e5)}
  function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
  function setHero(x){
    if(!x)return;
    if(imgEl&&x.i){imgEl.src=x.i;imgEl.alt=x.t||'';imgEl.style.display=''}
    if(tEl)tEl.textContent=x.t||'';
    if(dEl&&(x.d||x.x))dEl.textContent=x.d||x.x;
    if(mEl){var m=x.m||[];mEl.innerHTML=m.slice(0,3).map(function(v){return '<span>'+esc(v)+'</span>'}).join('')}
    if(lEl)lEl.href=x.u||'#';
    var now=new Date();
    if(dateEl&&D.live!==false){dateEl.textContent=en?(now.toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric'})):(now.getFullYear()+'年'+(now.getMonth()+1)+'月'+now.getDate()+'日')}
    if(strip&&x.k&&D.sets&&D.sets[x.k])renderStrip(D.sets[x.k]);
    else if(strip&&x.g)renderStrip(x.g);
  }
  function renderStrip(list){
    if(!list||!list.length)return;
    strip.innerHTML=list.map(function(x){
      var sub=x.s||(x.m&&x.m[0])||'';
      return '<a class="hd-tile" href="'+esc(x.u||'#')+'"><img src="'+esc(x.i)+'" alt="'+esc(x.t)+'" loading="lazy" decoding="async"><span class="cap"><b>'+esc(x.t)+'</b><span>'+esc(sub)+'</span></span></a>';
    }).join('');
  }
  function pick(off){
    var now=new Date(),k=key(now),di=dayIndex(now);
    if(D.days&&D.days.length){
      var hit=null;
      for(var i=0;i<D.days.length;i++){if(D.days[i].d===k){hit=D.days[i];break}}
      if(hit)return hit;
      return D.days[(di+off)%D.days.length];
    }
    if(D.items&&D.items.length)return D.items[(di+off)%D.items.length];
    return null;
  }
  var off=0;
  if(D.live!==false)setHero(pick(0));
  var btn=root.querySelector('[data-hd-swap]');
  if(btn)btn.addEventListener('click',function(){off++;setHero(pick(off))});
})();
