// Stereo DIBR. Rasterize each scanline as depth-aware segments. In a gap,
// pull colour from the farther surface, never stretch the foreground across it.
#include <algorithm>
#include <cmath>
#include <vector>
#include <cstdint>
#ifdef __APPLE__
#include <dispatch/dispatch.h>
#endif
struct Job {
    const float *depth;
    const uint8_t *rgb;
    uint8_t *out;
    int w,h;
    float halfShift;
};
static void scan(void *context,size_t task){
    auto &j=*static_cast<Job*>(context);
    int w=j.w, eye=task/j.h, y=task%j.h;
    auto depth=j.depth+y*w;
    auto rgb=j.rgb+y*w*3;
    auto out=j.out+task*w*3;
    float shift=eye==0 ? j.halfShift : -j.halfShift;
    thread_local std::vector<float> z;
    z.assign(w,-2.f);
    for(int i=0;i<w-1;i++){
        float a=depth[i],b=depth[i+1],x=i+shift*a,dx=1.f+shift*(b-a);
        if(dx<.01f || dx>2.5f) continue;
        int first=std::max(0,(int)std::ceil(x)),last=std::min(w-1,(int)std::floor(x+dx));
        for(int k=first;k<=last;k++){
            float t=(k-x)/dx,d=a+t*(b-a);
            if(z[k]>=d) continue;
            z[k]=d;
            for(int c=0;c<3;c++){
                auto in=rgb+i*3+c;
                out[k*3+c]=uint8_t(in[0]+t*(int(in[3])-int(in[0]))+.5f);
            }
        }
    }
    for(int i=0;i<w;) {
        if(z[i]>-1.f){i++;continue;}
        int l=i-1,r=i;
        while(r<w && z[r]<-1.f) r++;
        bool left=r==w || (l>=0 && z[l]<z[r]);
        for(;i<r;i++){
            int k=left ? l:r;
            // Keep very narrow smooth gaps continuous. On disocclusion fade into background.
            float t=(l>=0 && r<w && std::abs(z[l]-z[r])<.055f) ? float(i-l)/(r-l): -1.f;
            for(int c=0;c<3;c++){
                if(k<0 || k>=w) out[3*i+c]=rgb[3*i+c];
                else if(t<0.f) out[3*i+c]=out[3*k+c];
                else out[3*i+c]=uint8_t((1.f-t)*out[3*l+c]+t*out[3*r+c]+.5f);
            }
        }
    }
}
extern "C" void render(const float*depth,const uint8_t*rgb,uint8_t*out,int w,int h,float halfShift){
    Job j{depth,rgb,out,w,h,halfShift};
#ifdef __APPLE__
    dispatch_apply_f(2*h,dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),&j,scan);
#else
    for(int i=0;i<h*2;i++) scan(&j,i);
#endif
}
