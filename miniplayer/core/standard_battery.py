"""Read standard HID Battery Strength and Battery System relative charge."""
from dataclasses import dataclass
import hid


@dataclass(frozen=True)
class BatteryField:
    report_type: str
    report_id: int
    offset: int
    size: int
    minimum: int
    maximum: int


def battery_fields(descriptor):
    """Parse short HID items, including global push/pop and constant padding."""
    data=bytes(descriptor)
    pos=0
    globals_={0:0,1:0,2:0,7:0,8:0,9:0}
    stack=[]
    usages=[]
    usage_min=usage_max=None
    offsets={}
    fields=[]
    while pos<len(data):
        prefix=data[pos]
        pos+=1
        if prefix==0xFE:
            if pos+2>len(data): break
            pos+=2+data[pos]
            continue
        size=(0,1,2,4)[prefix & 3]
        if pos+size>len(data): break
        raw=data[pos:pos+size]
        pos+=size
        value=int.from_bytes(raw,'little')
        type_,tag=(prefix>>2)&3,prefix>>4
        if type_==1:
            if tag==10: stack.append(dict(globals_))
            elif tag==11:
                if stack: globals_=stack.pop()
            elif tag==1 or (tag==2 and globals_.get(1,0)<0):
                globals_[tag]=int.from_bytes(raw,'little',signed=True)
            else: globals_[tag]=value
        elif type_==2:
            usage=value if size==4 else (globals_.get(0,0)<<16)|value
            if tag==0: usages.append(usage)
            elif tag==1: usage_min=usage
            elif tag==2: usage_max=usage
        elif type_==0:
            if tag in (8,9,11):
                report_type={8:'input',9:'output',11:'feature'}[tag]
                report_id=globals_.get(8,0)
                key=(report_type,report_id)
                offset=offsets.get(key,0)
                count,bits=globals_.get(9,0),globals_.get(7,0)
                if count>4096 or bits>64 or offset>65536: return [],{}
                local=list(usages)
                if usage_min is not None and usage_max is not None and 0<=usage_max-usage_min<=4096:
                    local.extend(range(usage_min,usage_max+1))
                # Main flags must be Data, Variable, Absolute. A delta is not a level.
                if report_type!='output' and (value & 7) == 2 and 0<bits<=32:
                    for index in range(count):
                        usage=local[min(index,len(local)-1)] if local else None
                        if usage in (0x00060020, 0x00850064) and globals_.get(2,0)>globals_.get(1,0):
                            fields.append(BatteryField(report_type,report_id,offset+index*bits,bits,
                                                       globals_[1],globals_[2]))
                offsets[key]=offset+count*bits
            usages=[]
            usage_min=usage_max=None
    # hidapi get_*_report includes the report ID even when it is zero.
    return fields,{key:1+(bits+7)//8 for key,bits in offsets.items()}


def decode_field(field,report):
    data=bytes(report or b'')
    if not data or data[0]!=field.report_id or (len(data)-1)*8<field.offset+field.size:
        return None
    value=(int.from_bytes(data[1:],'little')>>field.offset)&((1<<field.size)-1)
    if field.minimum<0 and value&(1<<(field.size-1)):
        value-=1<<field.size
    if not field.minimum<=value<=field.maximum:
        return None
    return round((value-field.minimum)*100/(field.maximum-field.minimum))


class StandardHidReader:
    def __init__(self):
        self.cache={}

    def retain(self,paths):
        self.cache={path:value for path,value in self.cache.items() if path in paths}

    def read(self,path):
        cached=self.cache.get(path)
        if cached is not None and not cached[0]:
            return None
        dev=hid.device()
        try:
            dev.open_path(path)
            if cached is None:
                cached=battery_fields(dev.get_report_descriptor())
                self.cache[path]=cached
            fields,lengths=cached
            for field in fields:
                length=lengths[(field.report_type,field.report_id)]
                if not 1<length<=4096:
                    continue
                try:
                    report=(dev.get_feature_report if field.report_type=='feature' else dev.get_input_report)(field.report_id,length)
                    level=decode_field(field,report)
                    if level is not None:
                        return level
                except (OSError,ValueError):
                    continue
        except (OSError,ValueError,AttributeError):
            return None
        finally:
            dev.close()
        return None
