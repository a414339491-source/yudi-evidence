/* Isolated draft; see the header. No board value exists here. */
#include "yudi_ufs_description.h"
#include <string.h>
static uint64_t le64(const uint8_t *p){uint64_t v=0;for(int i=7;i>=0;--i)v=(v<<8)|p[i];return v;}
static uint32_t le32(const uint8_t *p){uint32_t v=0;for(int i=3;i>=0;--i)v=(v<<8)|p[i];return v;}
static int window(const struct yudi_ufs_blob *b, struct yudi_ufs_mmio_window *w){
    if(!b->data) return YUDI_UFS_OK; /* absent stays absent */
    if(b->bytes!=16) return YUDI_UFS_CAPABILITY;
    w->present=true; w->base=le64(b->data); w->bytes=le64(b->data+8); return YUDI_UFS_OK;}
static int cell(const struct yudi_ufs_blob *b, struct yudi_ufs_cell *c){
    if(!b->data) return YUDI_UFS_OK;
    if(b->bytes!=4) return YUDI_UFS_CAPABILITY;
    c->present=true; c->value=le32(b->data); return YUDI_UFS_OK;}
int yudi_ufs_description_from_blobs(const struct yudi_ufs_description_blobs *b,
    bool handover, struct yudi_ufs_board_description *out){
    if(!b||!out) return YUDI_UFS_ARGUMENT;
    memset(out,0,sizeof(*out));
    int rc;
    if((rc=window(&b->host,&out->host))||(rc=window(&b->phy,&out->phy))||
       (rc=window(&b->gcc,&out->gcc))||(rc=window(&b->clkref,&out->clkref))||
       (rc=window(&b->smmu,&out->smmu))||
       (rc=cell(&b->smmu_stream_id,&out->smmu_stream_id))||
       (rc=cell(&b->spi,&out->spi))||
       (rc=cell(&b->smmu_context_banks,&out->smmu_context_banks))||
       (rc=cell(&b->smmu_match_groups,&out->smmu_match_groups))){
        memset(out,0,sizeof(*out)); return rc; }
    out->smmu_handover_proven=handover;
    return YUDI_UFS_OK;}
int yudi_ufs_description_coherence(const struct yudi_ufs_board_description *d){
    if(!d) return YUDI_UFS_ARGUMENT;
    const struct yudi_ufs_mmio_window *w[]={&d->host,&d->phy,&d->gcc,&d->clkref,&d->smmu};
    for(size_t i=0;i<5;++i){ if(!w[i]->present) continue;
        if(!w[i]->base||!w[i]->bytes||w[i]->bytes>UINT64_MAX-w[i]->base)
            return YUDI_UFS_CAPABILITY;
        for(size_t j=i+1;j<5;++j){ if(!w[j]->present) continue;
            /* both non-wrapping checked for i; j checked in its turn,
             * so compare without forming a wrapping end for j */
            if(w[j]->bytes>UINT64_MAX-w[j]->base) return YUDI_UFS_CAPABILITY;
            if(w[i]->base < w[j]->base+w[j]->bytes &&
               w[j]->base < w[i]->base+w[i]->bytes) return YUDI_UFS_CAPABILITY; } }
    if(d->spi.present&&(d->spi.value<32||d->spi.value>=1020)) return YUDI_UFS_CAPABILITY;
    if((d->smmu_context_banks.present&&!d->smmu_context_banks.value)||
       (d->smmu_match_groups.present&&!d->smmu_match_groups.value)) return YUDI_UFS_CAPABILITY;
    return YUDI_UFS_OK;}
