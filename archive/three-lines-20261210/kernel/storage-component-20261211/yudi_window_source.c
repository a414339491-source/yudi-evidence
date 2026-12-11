#include "yudi_window_source.h"
#include <string.h>
static bool pow2(uint32_t v){return v&&!(v&(v-1));}
static bool fits(uint64_t o,uint64_t n,uint64_t cap){return n&&o<=cap&&n<=cap-o;}
static bool overlap(uint64_t a,uint64_t an,uint64_t b,uint64_t bn){
    return a < b+bn && b < a+an; }
int yudi_window_source_open(const struct yudi_ufs_provider *p,bool auth,
    uint64_t io,uint64_t in,uint64_t eo,uint64_t en,
    uint8_t *bounce,size_t bounce_bytes,struct yudi_window_source *out){
    struct yudi_ufs_capability c;
    if(!out) return YUDI_UFS_ARGUMENT;
    memset(out,0,sizeof(*out));
    if(!p||!p->describe||!p->read_blocks||!bounce) return YUDI_UFS_ARGUMENT;
    if(!auth) return YUDI_UFS_POLICY;
    memset(&c,0,sizeof(c));
    if(p->describe(p->ctx,&c)!=0) return YUDI_UFS_CAPABILITY;
    if(!c.disk_number_present||!c.geometry_present||!c.target_context_present)
        return YUDI_UFS_MISSING;
    if(!c.read_only||!pow2(c.lba_bytes)||4096u%c.lba_bytes||
       !c.capacity_bytes||c.capacity_bytes%c.lba_bytes||
       !c.max_transfer_bytes||c.max_transfer_bytes%c.lba_bytes||
       bounce_bytes<c.lba_bytes) return YUDI_UFS_CAPABILITY;
    if(io%c.lba_bytes||eo%c.lba_bytes||!fits(io,in,c.capacity_bytes)||
       !fits(eo,en,c.capacity_bytes)||overlap(io,in,eo,en))
        return YUDI_UFS_POLICY;
    out->provider=*p; out->capability=c;
    out->image_offset=io; out->image_bytes=in;
    out->envelope_offset=eo; out->envelope_bytes=en;
    out->bounce=bounce; out->bounce_bytes=bounce_bytes; out->open=true;
    return YUDI_UFS_OK;
}
static bool inside(uint64_t o,uint64_t n,uint64_t ro,uint64_t rn){
    return o>=ro && o-ro<=rn && n<=rn-(o-ro); }
int yudi_window_source_read_exact(void *ctx,uint64_t off,void *dst,
    size_t bytes,size_t *actual){
    struct yudi_window_source *s=ctx; uint8_t *out=dst;
    uint64_t done=0; uint32_t lba;
    if(actual) *actual=0;
    if(!s||!s->open||!out||!bytes) return YUDI_UFS_ARGUMENT;
    if(!inside(off,bytes,s->image_offset,s->image_bytes) &&
       !inside(off,bytes,s->envelope_offset,s->envelope_bytes))
        return YUDI_UFS_RANGE; /* zero provider reads */
    lba=s->capability.lba_bytes;
    while(done<bytes){
        uint64_t at=off+done,left=bytes-done; uint32_t skew=at%lba;
        uint32_t got=0; int rc;
        if(skew||left<lba){
            uint64_t take=lba-skew; if(take>left)take=left;
            rc=s->provider.read_blocks(s->provider.ctx,
                s->capability.disk_number,at/lba,1,s->bounce,&got);
            if(rc||got!=1) goto fail;
            memcpy(out+done,s->bounce+skew,(size_t)take); done+=take;
        }else{
            uint64_t chunk=left-(left%lba);
            if(chunk>s->capability.max_transfer_bytes)
                chunk=s->capability.max_transfer_bytes;
            rc=s->provider.read_blocks(s->provider.ctx,
                s->capability.disk_number,at/lba,(uint32_t)(chunk/lba),
                out+done,&got);
            if(rc||got!=chunk/lba) goto fail;
            done+=chunk;
        }
    }
    memset(s->bounce,0,s->bounce_bytes);
    if(actual) *actual=bytes;
    return YUDI_UFS_OK;
fail:
    memset(out,0,bytes); memset(s->bounce,0,s->bounce_bytes);
    return YUDI_UFS_TRANSPORT;
}
struct yudi_read_source yudi_window_source_as_read_source(
    struct yudi_window_source *s){
    struct yudi_read_source r; r.read_exact=yudi_window_source_read_exact;
    r.ctx=s; return r;
}
void yudi_window_source_close(struct yudi_window_source *s){
    if(s) memset(s,0,sizeof(*s));
}
