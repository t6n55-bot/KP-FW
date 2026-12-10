// minimal lossless JPEG (SOF3) decoder for DNG strips: any comps (sampling 1x1), predictor 1..7, no restarts
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
static uint8_t *d; static size_t n, p; static uint32_t bitbuf; static int bitcnt;
static int getbit(void){ if(!bitcnt){ uint8_t b=d[p++]; if(b==0xFF){ if(d[p]==0) p++; } bitbuf=b; bitcnt=8; } bitcnt--; return (bitbuf>>bitcnt)&1; }
static int getbits(int k){ int v=0; while(k--) v=(v<<1)|getbit(); return v; }
typedef struct { int mincode[17], maxcode[18], valptr[17]; uint8_t vals[256]; } huff;
static huff H[4];
static int decode(huff *h){ int code=0; for(int l=1;l<=16;l++){ code=(code<<1)|getbit(); if(h->maxcode[l]>=0 && code<=h->maxcode[l]) return h->vals[h->valptr[l]+code-h->mincode[l]]; } fprintf(stderr,"bad huff\n"); exit(1); }
static int diff(huff *h){ int s=decode(h); if(s==0) return 0; if(s==16) return 32768; int v=getbits(s); if(v<(1<<(s-1))) v-= (1<<s)-1; return v; }
int main(int argc,char**argv){
  FILE*f=fopen(argv[1],"rb"); fseek(f,0,2); n=ftell(f); fseek(f,0,0); d=malloc(n); fread(d,1,n,f); fclose(f);
  int P=0,Hh=0,W=0,C=0,pred=1,pt=0, tsel[4]={0};
  p=2;
  for(;;){ if(d[p]!=0xFF){fprintf(stderr,"marker?\n");return 1;} int m=d[p+1]; int L=(d[p+2]<<8)|d[p+3]; uint8_t*s=d+p+4;
    if(m==0xC3){ P=s[0]; Hh=(s[1]<<8)|s[2]; W=(s[3]<<8)|s[4]; C=s[5]; }
    else if(m==0xC4){ int q=0; while(q<L-2){ int tc=s[q]&15; huff*h=&H[tc]; int cnt[17],tot=0; for(int i=1;i<=16;i++){cnt[i]=s[q+i]; tot+=cnt[i];} memcpy(h->vals,s+q+17,tot);
        int code=0,k=0; for(int l=1;l<=16;l++){ h->valptr[l]=k; h->mincode[l]=code; code+=cnt[l]; k+=cnt[l]; h->maxcode[l]=cnt[l]?code-1:-1; code<<=1; } q+=17+tot; } }
    else if(m==0xDA){ int ns=s[0]; for(int i=0;i<ns;i++) tsel[i]=s[2+2*i]>>4; pred=s[1+2*ns]; pt=s[3+2*ns]&15; p+=2+L; break; }
    p+=2+L; }
  fprintf(stderr,"P=%d %dx%d C=%d pred=%d pt=%d\n",P,W,Hh,C,pred,pt);
  int RW=W*C; uint16_t *o=malloc((size_t)RW*Hh*2);
  for(int y=0;y<Hh;y++) for(int x=0;x<W;x++) for(int c=0;c<C;c++){
    int i=y*RW+x*C+c, px;
    if(y==0 && x==0) px=1<<(P-pt-1);
    else if(y==0) px=o[i-C];
    else if(x==0) px=o[i-RW];
    else { int a=o[i-C], b=o[i-RW], cc=o[i-RW-C];
      switch(pred){case 1:px=a;break;case 2:px=b;break;case 3:px=cc;break;case 4:px=a+b-cc;break;case 5:px=a+((b-cc)>>1);break;case 6:px=b+((a-cc)>>1);break;default:px=(a+b)>>1;} }
    o[i]=(uint16_t)(px+diff(&H[tsel[c]])); }
  FILE*g=fopen(argv[2],"wb"); fwrite(o,2,(size_t)RW*Hh,g); fclose(g); fprintf(stderr,"wrote %dx%d\n",RW,Hh); return 0; }
