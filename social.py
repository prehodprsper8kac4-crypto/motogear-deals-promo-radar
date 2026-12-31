# ::ILANG
# [TYPE:share-card][LANG:zh]
# ::RULE{仅从实际构建统计生成社交预览图 不伪造数量}
import struct
import zlib


def render(path, plans, providers):
    glyphs = dict(zip("0123456789AIDEHLNOPRSTV+",
        "75557 26227 71747 71717 55711 74717 74757 71111 75757 75717 25755 72227 65556 74647 55755 44447 55555 75557 75744 65655 74717 72222 55552 02720".split()))
    w,h = 1200,630
    canvas = [bytearray(bytes.fromhex('15231f')*w) for _ in range(h)]

    def box(x,y,width,height,color):
        line = bytes.fromhex(color)*width
        for row in canvas[y:y+height]:
            row[x*3:(x+width)*3] = line

    def line(text,y,scale,color):
        x = (w-(4*len(text)-1)*scale)//2
        for char in text:
            for j,bits in enumerate(glyphs.get(char,'00000')):
                for k in range(3):
                    if int(bits) & (4>>k):
                        box(x+k*scale,y+j*scale,scale,scale,color)
            x += 4*scale

    line('PLAN RADAR',77,11,'f9f9ef')
    line('VPS + AI',210,30,'baff9d')
    line(f'{plans} PLANS',431,12,'e2ddff')
    line(f'{providers} PROVIDERS',525,8,'ffffff')

    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    pixels = b''.join(b'\0'+row for row in canvas)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))
                     +chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b''))
