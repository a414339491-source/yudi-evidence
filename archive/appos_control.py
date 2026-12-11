"""AppOS codec 14 only; use unmodified libzbitmap as decoder, not a new decoder."""
import collections,hashlib,json,os,pathlib,sys,time
from ctypes import CDLL,c_size_t,c_int,c_void_p,POINTER,byref,create_string_buffer
from struct import unpack_from
from uuid import UUID
from dissect.apfs import APFS
from dissect.apfs.c_apfs import c_apfs
from dissect.apfs.objects.fs import XAttr
from dissect.apfs.cursor import Cursor
from dissect.apfs.util import parse_fs_object_key
class AuditError(Exception): pass
def need(ok,msg):
    if not ok:raise AuditError(msg)
def hashes(b):return hashlib.sha256(b).hexdigest()
def cdecode(chunk,expected,func,eid):
    if chunk[0]&15==15: b=chunk[1:]
    else:
        need(chunk.startswith(b'ZBM\x09'),f'unknown bitmap chunk prefix {eid}')
        dest=create_string_buffer(expected); src=create_string_buffer(chunk); n=c_size_t(0)
        ret=func(dest,expected,src,len(chunk),byref(n))
        need(ret==0 and n.value==expected,f'libzbitmap result {ret}, {n.value}, expected {expected}, entry {eid}')
        b=dest.raw
    need(len(b)==expected,f'wrong decoded length {eid}');return b
def test(path):
    begin=time.monotonic(); fixture_expected='2d165ef8f6180c18318833b8a12d104ab177fd75ff4dadf96a5032a59dc834e30a214eb225e75355c45a7640bc9fb91e'
    with open(path,'rb') as f: need(hashlib.file_digest(f,'sha384').hexdigest()==fixture_expected,'wrong AppOS input')
    d=CDLL('./libzbitmap.so').zbm_decompress;d.argtypes=[c_void_p,c_size_t,c_void_p,c_size_t,POINTER(c_size_t)];d.restype=c_int
    with open(path,'rb') as f:
        a=APFS(f); v,=a.volumes; bsize=a.block_size
        need(bsize==4096 and a.block_count*bsize==os.fstat(f.fileno()).st_size and v.is_sealed and not v.is_encrypted and bytes(v.object.apfs_vol_uuid)==UUID('[REDACTED]').bytes,'invalid control volume')
        codec={}; fork={}; records=collections.defaultdict(list); ext=collections.defaultdict(list)
        for k,b in v.cursor().walk():
            oid,tp=parse_fs_object_key(k); tp=int(tp)
            if tp==4:
                x=XAttr(None,k,b)
                if x.name=='com.apple.decmpfs':
                    need(c_apfs.XATTR.DATA_STREAM not in x.flags,'external decmpfs header is unsupported')
                    h=c_apfs.decmpfs_header(x.value.xdata)
                    need(h.magic.to_bytes(4,'big')==c_apfs.DECMPFS_MAGIC,'invalid decmpfs header')
                    codec[oid]=(h.algorithm,h.uncompressed_size)
                elif x.name=='com.apple.ResourceFork' and c_apfs.XATTR.DATA_STREAM in x.flags:
                    ds=c_apfs.j_xattr_dstream(x.value.xdata);fork[oid]=(ds.xattr_obj_id,ds.dstream.size)
            elif tp==13:
                need(len(k)==16 and len(b)==35 and k[15]==1 and b[2]==32,'unsupported FILE_INFO')
                off=int.from_bytes(k[8:15],'little'); blocks=unpack_from('<H',b)[0];need(off%bsize==0 and 0<blocks<=4,'unsupported coverage')
                records[oid].append((off,blocks,b[3:]))
        for k,b in Cursor(v.fext_tree).walk():
            x=c_apfs.fext_tree_key(k); y=c_apfs.fext_tree_val(b)
            ext[x.private_id].append((x.logical_addr,y.phys_block_num,y.len_and_flags&c_apfs.J_FILE_EXTENT_LEN_MASK))
        mapping={fork[x][0]:(x,n,fork[x][1]) for x,(c,n) in codec.items() if c==14 and x in fork}
        need(len(mapping)==sum(1 for x,(c,n) in codec.items() if c==14),'duplicate or missing resource stream')
        selected=sum(len(records.get(x,())) for x in mapping);need(selected==2349,'unexpected compressed coverage')
        good=0;counter=collections.Counter();errors=[];neg=None; decoded=0
        for so,(oid,length,fsz) in sorted(mapping.items()):
            try:
                if not records.get(so):continue
                pieces=[];at=0
                for logical,physical,span in sorted(ext[so]):
                    need(at==logical and span%bsize==0 and 0<physical and physical+span//bsize<=a.block_count,'invalid resource extent')
                    f.seek(physical*bsize); g=f.read(span);need(len(g)==span,'cannot read full extent')
                    pieces.append(g); at+=span
                need(at>=fsz and 0<length,'short resource fork')
                raw=b''.join(pieces)[:fsz]
                count=(length+65535)//65536; header=4*(count+1)
                need(len(raw)>header,'short chunk table')
                offsets=unpack_from('<'+'I'*(count+1),raw)
                need(offsets[0]>=header and offsets[-1]<=len(raw) and all(s<e for s,e in zip(offsets,offsets[1:])),'invalid chunk table')
                outs=[]
                for n,(s,e) in enumerate(zip(offsets,offsets[1:])):
                    expected=min(65536,length-n*65536)
                    outs.append(cdecode(raw[s:e],expected,d,(so,n)))
                plain=b''.join(outs);need(len(plain)==length,'bad file length');decoded+=len(plain)
                for off,n,wanted in records[so]:
                    need(off<length and off+n*bsize<=((length+bsize-1)//bsize)*bsize,'record exceeds padded logical file')
                    measured=hashlib.sha256(plain[off:off+n*bsize].ljust(n*bsize,b'\0')).digest()
                    need(measured==wanted,f'FILE_INFO SHA256 mismatch {off}:{n}')
                    good+=1;counter[n]+=1
                if so==21:
                    need(count==1 and len(records[so])==1,'wrong calibration witness')
                    start,end=offsets; chunk=bytearray(raw[start:end]); chunk[19]^=1
                    bad=cdecode(bytes(chunk),length,d,(so,0))
                    _,bn,w=records[so][0]
                    neg=hashes(bad.ljust(bn*bsize,b'\0'))
                    need(neg!=w.hex() and neg=='9768cc3be4cb3547b343cbf6bdf28a47b7e1991f2c0f0071a7ea88ffd9ed8f76','negative did not reject')
            except Exception as e:
                errors.append({'stream':so,'inode':oid,'error':str(e)})
                if len(errors)==10:break
    with open(path,'rb') as f: need(hashlib.file_digest(f,'sha384').hexdigest()==fixture_expected,'fixture changed')
    out={'selected':selected,'matching':good,'count_by_blocks':dict(counter),'decoded_bytes':decoded,'negative_hash_rejected':neg,'fixture_sha384':fixture_expected,'seconds_local_end_to_end':round(time.monotonic()-begin,4),'errors_first_10':errors}
    print(json.dumps(out,indent=2));return good==selected and not errors and neg
if __name__=='__main__':sys.exit(0 if test(sys.argv[1]) else 1)
