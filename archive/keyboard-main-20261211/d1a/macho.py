import struct
class M:
    def __init__(self,data,off=0):
        self.d=data; self.off=off
        magic,cpu,sub,ftype,ncmds,sizeof,flags,res=struct.unpack_from('<IIIIIIII',data,off)
        self.magic,self.cpu,self.sub,self.ftype,self.ncmds,self.sizeof,self.flags=magic,cpu,sub,ftype,ncmds,sizeof,flags
        self.cmds=[]; p=off+32
        for _ in range(ncmds):
            cmd,sz=struct.unpack_from('<II',data,p); self.cmds.append((cmd,sz,p)); p+=sz
    def segments(self):
        out=[]
        for cmd,sz,p in self.cmds:
            if cmd==0x19:
                name=self.d[p+8:p+24].split(b'\0')[0].decode()
                vmaddr,vmsize,fileoff,filesize,maxp,initp,nsects,flags=struct.unpack_from('<QQQQIIII',self.d,p+24)
                sects=[]
                q=p+72
                for i in range(nsects):
                    sn=self.d[q:q+16].split(b'\0')[0].decode(); sg=self.d[q+16:q+32].split(b'\0')[0].decode()
                    addr,size=struct.unpack_from('<QQ',self.d,q+32); offset,align,reloff,nrel,fl=struct.unpack_from('<IIIII',self.d,q+48)
                    sects.append(dict(name=sn,seg=sg,addr=addr,size=size,offset=offset,flags=fl)); q+=80
                out.append(dict(name=name,vmaddr=vmaddr,vmsize=vmsize,fileoff=fileoff,filesize=filesize,nsects=nsects,sects=sects))
        return out
    def symtab(self):
        for cmd,sz,p in self.cmds:
            if cmd==0x2:
                return struct.unpack_from('<IIII',self.d,p+8)
        return None
    def symbols(self):
        st=self.symtab()
        if not st: return []
        symoff,nsyms,stroff,strsize=st; out=[]
        # fileoff in fileset member are absolute? typically member file offsets absolute in collection? caller can test
        for i in range(nsyms):
            n_strx,n_type,n_sect,n_desc,n_value=struct.unpack_from('<IBBHQ',self.d,symoff+i*16)
            if n_strx:
                e=self.d.find(b'\0',stroff+n_strx); name=self.d[stroff+n_strx:e].decode('utf-8','replace')
            else: name=''
            out.append((name,n_type,n_sect,n_desc,n_value))
        return out
