// Isolated transport test. No project APIs, real credentials or remote model endpoints.
async function runModelProbe(request, port, storage) {
    if (!Number.isInteger(port) || port < 1024 || port > 65535) throw Error('Invalid test port');
    const tag = 'pado-test-' + Date.now() + '-' + Math.random().toString(36).slice(2);
    const body = JSON.stringify({model:'probe',messages:[{role:'user',content:'ping'}],stream:false});
    const result = {};
    if (storage) {
        let written=false;
        try {
            written=await storage.setExtensionUserConfig(tag,'demo-theme');
            result.preference=written && await storage.getExtensionUserConfig(tag)==='demo-theme'
                ? 'roundtrip' : 'unavailable';
        } catch { result.preference='unavailable'; }
        finally {
            if (written) {
                try { result.removed=await storage.deleteExtensionUserConfig(tag); }
                catch { result.removed=false; }
            }
        }
    }
    async function check(test) {
        const url='http://127.0.0.1:'+port+'/'+test+'/chat/completions';
        const response=await request(url,'POST',body,{headers:{
            'Content-Type':'application/json',Authorization:'Bearer '+tag
        }});
        if (response.status!==200) return 'http-'+response.status;
        try {
            const message=JSON.parse(await response.text()).choices?.[0]?.message;
            return message?.role==='assistant' && message.content==='pong' ? 'ok' : 'invalid';
        } catch { return 'invalid'; }
    }
    for (const test of ['success','unauthorized','rate','unavailable','malformed','no-cors','slow']) {
        let timer;
        try {
            const deadline=new Promise(resolve=>{
                timer=setTimeout(()=>resolve('timeout'),test==='slow'?250:4000);
            });
            result[test]=await Promise.race([check(test),deadline]);
        } catch { result[test]='blocked-or-network'; }
        finally { clearTimeout(timer); }
        if (test==='success' && result[test]==='blocked-or-network') break;
    }
    return result;
}
