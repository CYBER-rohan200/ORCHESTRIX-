// Only the public lesson topic belongs in Commons search, never a chat transcript.
async function commonsDiagram(concept,article,button){
    if(!concept || /@|https?:|person_|student|attendance|phone|email|[0-9]{5}/i.test(concept)) return false;
    let topic=concept.replace(/\b(detailed|illustration|diagram|stages|process|explained|basic|showing|of the|steps|simple|labeled)\b/gi,' ').replace(/[^\p{L}\d ]/gu,' ').trim().split(/\s+/).slice(0,5).join(' ');
    if(/water cycle|hydrolog/i.test(topic))topic='water cycle';
    if(/photosynthesis/i.test(topic))topic='photosynthesis';
    if(!topic)return false;
    button.textContent='Searching Wikimedia Commons…';
    log('Searching Wikimedia Commons for a teaching diagram.','sent');
    const params=new URLSearchParams({origin:'*',action:'query',generator:'search',gsrsearch:topic+' diagram English',gsrnamespace:6,gsrlimit:12,prop:'imageinfo',iiprop:'url|extmetadata',iiextmetadatafilter:'Artist|LicenseShortName|LicenseUrl',iiurlwidth:960,format:'json'});
    const known={'water cycle':'File:Water cycle.png|File:Diagram of the Water Cycle.jpg','photosynthesis':'File:Photosynthesis en.svg'};
    if(known[topic]){
        for(const key of ['generator','gsrsearch','gsrnamespace','gsrlimit'])params.delete(key);
        params.set('titles',known[topic]);
    }else params.set('gsrsearch',topic+' diagram');
    const response=await fetch('https://commons.wikimedia.org/w/api.php?'+params,{credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(9000)});
    if(!response.ok)throw Error('Commons HTTP '+response.status);
    const pages=Object.values((await response.json()).query?.pages || {}).sort((a,b)=>a.index-b.index);
    const words=topic.toLowerCase().split(' ').filter(w=>w.length>2);
    let attempts=0;
    for(const page of pages){
        const info=page.imageinfo?.[0],meta=info?.extmetadata;
        const license=meta?.LicenseShortName?.value || '';
        const title=page.title.slice(5);
        if(!/^(CC BY(-SA)? [1-4]\.0|CC0|Public domain)/i.test(license) ||
           !/\.(png|svg|jpe?g|webp)$/i.test(title) ||
           !words.some(w=>title.toLowerCase().includes(w)) ||
           !/^https:\/\/(?:upload|thumb)\.wikimedia\.org\//.test(info.thumburl) ||
           !/^https:\/\/commons\.wikimedia\.org\//.test(info.descriptionurl))continue;
        if(++attempts>3)break;
        const img=new Image();
        img.referrerPolicy='no-referrer';
        img.className='rounded-xl w-full mt-3 bg-white';
        img.alt=title;
        img.src=info.thumburl;
        try{await Promise.race([img.decode(),new Promise((_,reject)=>setTimeout(reject,5000))]);}catch{continue;}
        const link=(parent,label,url)=>{
            const a=add(parent,'a',label,'underline text-teal-300');
            a.href=url;a.target='_blank';a.rel='noopener noreferrer';
            return a;
        };
        button.textContent='Web diagram · Wikimedia Commons';
        const figure=add(article,'figure');
        link(figure,'',info.descriptionurl).append(img);
        const caption=add(figure,'figcaption','','hubInfo mt-2');
        link(caption,title,info.descriptionurl);
        const author=(meta.Artist?.value||'See source for credits').replace(/<[^>]+>/g,' ').replace(/\s+/g,' ').trim();
        caption.append(' · '+author+' · ');
        link(caption,license,/^https:\/\/creativecommons\.org\//.test(meta.LicenseUrl?.value)?meta.LicenseUrl.value:info.descriptionurl);
        turns.scrollTop=img.offsetTop-turns.firstElementChild.offsetTop;
        log('Wikimedia Commons diagram loaded · '+license,'ok');
        return true;
    }
    return false;
}

