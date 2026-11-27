import json,os,smtplib,ssl
from email.message import EmailMessage
from urllib import request,error
from .ledger import address,incident_name

def send_code(to,code):
    host=os.getenv("RZ404_SMTP_HOST");sender=os.getenv("RZ404_SMTP_FROM")
    if not host or not sender:raise ValueError("Configure SMTP host and sender, or use the synthetic demo.")
    note=EmailMessage();note["From"]=address(sender);note["To"]=address(to);note["Subject"]="RZ404 mailbox verification"
    note.set_content("Your RZ404 verification code is "+code+". It expires in five minutes. Ignore this email if you did not request enrollment.")
    with smtplib.SMTP_SSL(host,int(os.getenv("RZ404_SMTP_PORT","465")),context=ssl.create_default_context(),timeout=8) as mail:
        if os.getenv("RZ404_SMTP_USER"):mail.login(os.environ["RZ404_SMTP_USER"],os.environ.get("RZ404_SMTP_PASSWORD",""))
        mail.send_message(note)
class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None
def catalogue(name,opener=None):
    name=incident_name(name)
    client=opener or request.build_opener(NoRedirect())
    req=request.Request("https://haveibeenpwned.com/api/v3/breach/"+name,headers={"User-Agent":"RZ404-owner-privacy-ledger/0.1","Accept":"application/json"})
    try:
        with client.open(req,timeout=6) as response:raw=response.read(65537)
    except (error.URLError,OSError) as exc:raise ValueError("Public catalogue unavailable. Your notice remains unchanged.") from exc
    if len(raw)>65536:raise ValueError("Catalogue response exceeded size limit.")
    try:data=json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise ValueError("Invalid catalogue reply.") from exc
    if not isinstance(data,dict) or data.get("Name","")!=name:raise ValueError("Catalogue name mismatch.")
    classes=data.get("DataClasses")
    if not isinstance(classes,list) or len(classes)>100 or any(not isinstance(v,str) or not v.isprintable() or not 0<len(v)<=100 for v in classes):raise ValueError("Unsupported catalogue response.")
    return classes
