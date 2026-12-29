#import <Foundation/Foundation.h>
#import <VideoToolbox/VideoToolbox.h>
#import <VideoToolbox/VTFrameProcessor_SuperResolutionScaler.h>
#include <arm_neon.h>
#include <simd/simd.h>
#include <math.h>
static VTFrameProcessorFrame *frame(int w,int h,CMTime t){
 CVPixelBufferRef b=NULL;
 CVReturn e=CVPixelBufferCreate(kCFAllocatorDefault,w,h,kCVPixelFormatType_64RGBAHalf,(__bridge CFDictionaryRef)@{(id)kCVPixelBufferIOSurfacePropertiesKey:@{},(id)kCVPixelBufferMetalCompatibilityKey:@YES},&b);
 if(e!=0){fprintf(stderr,"buffer error %d\n",e); exit(2);}
 VTFrameProcessorFrame *f=[[VTFrameProcessorFrame alloc]initWithBuffer:b presentationTimeStamp:t];
 CVPixelBufferRelease(b);return f;
}
static void intoHalf(CVPixelBufferRef b,const uint8_t *pixels){
 CVPixelBufferLockBaseAddress(b,0);
 uint8_t *dst=CVPixelBufferGetBaseAddress(b); size_t step=CVPixelBufferGetBytesPerRow(b);
 dispatch_apply(1080,dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^(size_t y){
  const uint8_t *src=pixels+1920*4*y; float16_t *out=(float16_t *)(dst+step*y);
  for(size_t x=0;x<1920*4;x+=8){
   float16x8_t v=vcvtq_f16_u16(vmovl_u8(vld1_u8(src+x)));
   vst1q_f16(out+x, vmulq_n_f16(v,1.0/255.0));
  }
 });
 CVPixelBufferUnlockBaseAddress(b,0);
}
static void reduce2x(CVPixelBufferRef b,uint8_t *pixels){
 CVPixelBufferLockBaseAddress(b,kCVPixelBufferLock_ReadOnly);
 const uint8_t *data=CVPixelBufferGetBaseAddress(b); size_t step=CVPixelBufferGetBytesPerRow(b);
 dispatch_apply(2160,dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^(size_t y){
  const float16_t *r=(const float16_t *)(data+2*y*step),*s=(const float16_t *)(data+(2*y+1)*step);
  uint8_t *out=pixels+3840*4*y;
  for(size_t x=0;x<3840;x+=2){
   float16x8_t a=vaddq_f16(vld1q_f16(r+x*8),vld1q_f16(s+x*8));
   float16x8_t b=vaddq_f16(vld1q_f16(r+x*8+8),vld1q_f16(s+x*8+8));
   float16x8_t sum=vcombine_f16(vadd_f16(vget_low_f16(a),vget_high_f16(a)),vadd_f16(vget_low_f16(b),vget_high_f16(b)));
   vst1_u8(out+x*4,vqmovn_u16(vcvtnq_u16_f16(vmulq_n_f16(sum,63.75))));
  }
 });
 CVPixelBufferUnlockBaseAddress(b,kCVPixelBufferLock_ReadOnly);
}
int main(int argc, char**argv){@autoreleasepool{
 int fps=argc>1?atoi(argv[1]):24;
 if(fps<1 || fps>60)return 1;
 VTSuperResolutionScalerConfiguration *c=[[VTSuperResolutionScalerConfiguration alloc] initWithFrameWidth:1920 frameHeight:1080 scaleFactor:4 inputType:VTSuperResolutionScalerConfigurationInputTypeVideo usePrecomputedFlow:NO qualityPrioritization:VTSuperResolutionScalerConfigurationQualityPrioritizationNormal revision:VTSuperResolutionScalerConfigurationRevision1];
 if(c && argc>2 && strcmp(argv[2],"--download")==0 && c.configurationModelStatus!=2){
    dispatch_semaphore_t ready=dispatch_semaphore_create(0);
    [c downloadConfigurationModelWithCompletionHandler:^(NSError *error){
       if (error)NSLog(@"Download status %@",error);
       dispatch_semaphore_signal(ready);
    }];
    dispatch_semaphore_wait(ready,dispatch_time(DISPATCH_TIME_NOW,300*NSEC_PER_SEC));
 }
 if(!c || c.configurationModelStatus!=2){ NSLog(@"SR model unavailable %ld",(long)c.configurationModelStatus);return 2; }
 NSError *err=nil;VTFrameProcessor *p=[VTFrameProcessor new];
 if(![p startSessionWithConfiguration:c error:&err]){NSLog(@"Session error %@",err);return 3;}
 const size_t bytes=1920*1080*4;
 uint8_t *src=malloc(bytes), *output=malloc(bytes*4);
 VTFrameProcessorFrame *prev=nil,*prevOut=nil;
 int i=0;
 while(1){@autoreleasepool{
   size_t n=fread(src,1,bytes,stdin);
   if(!n)break;
   if(n!=bytes)return 4;
   CMTime t=CMTimeMake(i,fps);
   VTFrameProcessorFrame *in=frame(1920,1080,t), *out=frame(7680,4320,t);
   intoHalf(in.buffer,src);
   VTSuperResolutionScalerParameters *par=[[VTSuperResolutionScalerParameters alloc] initWithSourceFrame:in previousFrame:prev previousOutputFrame:prevOut opticalFlow:nil submissionMode:i==0?VTSuperResolutionScalerParametersSubmissionModeRandom:VTSuperResolutionScalerParametersSubmissionModeSequential destinationFrame:out];
   if(!par|| ![p processWithParameters:par error:&err]){NSLog(@"Process error %@ frame %d",err,i);return 5;}
   reduce2x(out.buffer,output);
   if(fwrite(output,1,bytes*4,stdout)!=bytes*4)return 6;
   prev=in;prevOut=out;i++;
   if(i==1||i%12==0)NSLog(@"SR frames %d",i);
 }}
 [p endSession];NSLog(@"SR complete %d",i);free(src);free(output);return i?0:7;
}}
