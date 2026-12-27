// SPDX-License-Identifier: MIT
// PRAGMATA: two alternating RGBA8 game frames, one midpoint. The caller
// owns image layout transitions, the initial/final barriers and FG fences.
// All descriptor sets are immutable for the lifetime of a chain.
#include "prg_flow_spv.h"
#ifdef __ANDROID__
#define PF(fn) vk.fn
#else
#define PF(fn) fn
#endif

typedef struct {
    VkExtent2D extent;
    VkDescriptorSetLayout dsl;
    VkPipelineLayout layout;
    VkDescriptorPool pool;
    VkDescriptorSet set[2];
    VkPipeline search, warp;
    VkBuffer flow;
    VkDeviceMemory memory;
    VkSampler sampler;
} prg_flow;

static void prg_flow_free(prg_flow *f, VkDevice dev) {
    if (f->search) PF(vkDestroyPipeline)(dev,f->search,NULL);
    if (f->warp) PF(vkDestroyPipeline)(dev,f->warp,NULL);
    if (f->pool) PF(vkDestroyDescriptorPool)(dev,f->pool,NULL);
    if (f->layout) PF(vkDestroyPipelineLayout)(dev,f->layout,NULL);
    if (f->dsl) PF(vkDestroyDescriptorSetLayout)(dev,f->dsl,NULL);
    if (f->flow) PF(vkDestroyBuffer)(dev,f->flow,NULL);
    if (f->memory) PF(vkFreeMemory)(dev,f->memory,NULL);
    if (f->sampler) PF(vkDestroySampler)(dev,f->sampler,NULL);
    *f=(prg_flow){0};
}

static VkPipeline prg_pipeline(VkDevice dev,VkPipelineLayout layout,
                               const uint32_t *code,size_t bytes) {
    VkShaderModuleCreateInfo si={.sType=VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,
        .codeSize=bytes,.pCode=code};
    VkShaderModule module=VK_NULL_HANDLE;
    if(PF(vkCreateShaderModule)(dev,&si,NULL,&module)!=VK_SUCCESS)return VK_NULL_HANDLE;
    VkComputePipelineCreateInfo ci={.sType=VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,
        .stage={.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,
                .stage=VK_SHADER_STAGE_COMPUTE_BIT,.module=module,.pName="main"},
        .layout=layout,.basePipelineIndex=-1};
    VkPipeline out=VK_NULL_HANDLE;
    VkResult r=PF(vkCreateComputePipelines)(dev,VK_NULL_HANDLE,1,&ci,NULL,&out);
    PF(vkDestroyShaderModule)(dev,module,NULL);
    return r==VK_SUCCESS ? out : VK_NULL_HANDLE;
}

static int prg_flow_init(prg_flow *f,VkPhysicalDevice pd,VkDevice dev,VkExtent2D extent,
                         VkImageView first,VkImageView second,VkImageView output) {
    if(!first || !second || !output || !extent.width || !extent.height ||
       extent.width>4096 || extent.height>4096)return 0;
    f->extent=extent;
    VkDeviceSize bytes=((extent.width+15)/16)*((extent.height+15)/16)*16u;
    VkBufferCreateInfo bi={.sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=bytes,
        .usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT,.sharingMode=VK_SHARING_MODE_EXCLUSIVE};
    if(PF(vkCreateBuffer)(dev,&bi,NULL,&f->flow))goto fail;
    VkMemoryRequirements req;
    PF(vkGetBufferMemoryRequirements)(dev,f->flow,&req);
    VkPhysicalDeviceMemoryProperties mem;
    PF(vkGetPhysicalDeviceMemoryProperties)(pd,&mem);
    uint32_t type=0;
    for(;type<mem.memoryTypeCount;type++)
        if((req.memoryTypeBits & (1u<<type)) &&
           (mem.memoryTypes[type].propertyFlags & VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT))break;
    if(type==mem.memoryTypeCount)goto fail;
    VkMemoryAllocateInfo ai={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,
        .allocationSize=req.size,.memoryTypeIndex=type};
    if(PF(vkAllocateMemory)(dev,&ai,NULL,&f->memory) ||
       PF(vkBindBufferMemory)(dev,f->flow,f->memory,0))goto fail;
    VkSamplerCreateInfo si={.sType=VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO,
        .magFilter=VK_FILTER_LINEAR,.minFilter=VK_FILTER_LINEAR,
        .addressModeU=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE,
        .addressModeV=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE,
        .addressModeW=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE};
    if(PF(vkCreateSampler)(dev,&si,NULL,&f->sampler))goto fail;
    VkDescriptorSetLayoutBinding binds[4];
    for(unsigned i=0;i<4;i++)binds[i]=(VkDescriptorSetLayoutBinding){
        .binding=i,.descriptorType=i<2?VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER:
                    i==2?VK_DESCRIPTOR_TYPE_STORAGE_BUFFER:VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,
        .descriptorCount=1,.stageFlags=VK_SHADER_STAGE_COMPUTE_BIT};
    VkDescriptorSetLayoutCreateInfo ds={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,
        .bindingCount=4,.pBindings=binds};
    if(PF(vkCreateDescriptorSetLayout)(dev,&ds,NULL,&f->dsl))goto fail;
    VkPipelineLayoutCreateInfo pl={.sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,
        .setLayoutCount=1,.pSetLayouts=&f->dsl};
    if(PF(vkCreatePipelineLayout)(dev,&pl,NULL,&f->layout))goto fail;
    f->search=prg_pipeline(dev,f->layout,prg_flow_spv,sizeof(prg_flow_spv));
    f->warp=prg_pipeline(dev,f->layout,prg_warp_spv,sizeof(prg_warp_spv));
    if(!f->search || !f->warp)goto fail;
    VkDescriptorPoolSize sizes[]={{VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,4},
                                  {VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,2},{VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,2}};
    VkDescriptorPoolCreateInfo pi={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,
        .maxSets=2,.poolSizeCount=3,.pPoolSizes=sizes};
    if(PF(vkCreateDescriptorPool)(dev,&pi,NULL,&f->pool))goto fail;
    VkDescriptorSetLayout layouts[]={f->dsl,f->dsl};
    VkDescriptorSetAllocateInfo alloc={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,
        .descriptorPool=f->pool,.descriptorSetCount=2,.pSetLayouts=layouts};
    if(PF(vkAllocateDescriptorSets)(dev,&alloc,f->set))goto fail;
    VkImageView frame[]={first,second};
    VkDescriptorBufferInfo buf={f->flow,0,bytes};
    for(unsigned k=0;k<2;k++){
        VkDescriptorImageInfo img[]={{f->sampler,frame[1-k],VK_IMAGE_LAYOUT_GENERAL},
                                      {f->sampler,frame[k],VK_IMAGE_LAYOUT_GENERAL},
                                      {VK_NULL_HANDLE,output,VK_IMAGE_LAYOUT_GENERAL}};
        VkWriteDescriptorSet w[4];
        for(unsigned i=0;i<4;i++)w[i]=(VkWriteDescriptorSet){
            .sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,.dstSet=f->set[k],.dstBinding=i,
            .descriptorType=binds[i].descriptorType,.descriptorCount=1,
            .pImageInfo=i==2?NULL:&img[i==3?2:i],.pBufferInfo=i==2?&buf:NULL};
        PF(vkUpdateDescriptorSets)(dev,4,w,0,NULL);
    }
    return 1;
fail:
    prg_flow_free(f,dev);
    return 0;
}

static void prg_flow_run(prg_flow *f,VkCommandBuffer cb,unsigned current) {
    uint32_t w=f->extent.width,h=f->extent.height;
    PF(vkCmdBindDescriptorSets)(cb,VK_PIPELINE_BIND_POINT_COMPUTE,f->layout,0,1,&f->set[current&1u],0,NULL);
    PF(vkCmdBindPipeline)(cb,VK_PIPELINE_BIND_POINT_COMPUTE,f->search);
    PF(vkCmdDispatch)(cb,(w+15)/16,(h+15)/16,1);
    VkMemoryBarrier barrier={.sType=VK_STRUCTURE_TYPE_MEMORY_BARRIER,
        .srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT,.dstAccessMask=VK_ACCESS_SHADER_READ_BIT};
    PF(vkCmdPipelineBarrier)(cb,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,
                             0,1,&barrier,0,NULL,0,NULL);
    PF(vkCmdBindPipeline)(cb,VK_PIPELINE_BIND_POINT_COMPUTE,f->warp);
    PF(vkCmdDispatch)(cb,(w+7)/8,(h+7)/8,1);
}
#undef PF
