class T:
    d={}
    def put_item(s,Item,**k): s.d[Item["id"]]=Item
    def get_item(s,Key,**k):
        v=s.d.get(Key["id"]); return {"Item":v} if v else {}
def resource(*a,**k):
    class R:
        def Table(s,n): return T()
    return R()
