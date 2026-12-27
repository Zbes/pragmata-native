// Synthetic Vulkan regression for the APK's actual two-pass interpolator.
// Requires only a compute-capable Vulkan device (CI uses lavapipe).
#include <vulkan/vulkan.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "prg_flow.inc"

enum { W = 157, H = 101, BYTES = 4 * W * H };
static const VkImageSubresourceRange color_range = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
static VkPhysicalDevice gpu;
static VkDevice device;
static VkQueue queue;
static VkCommandBuffer cmd;
static VkFence done;
static VkImage image[3];
static VkDeviceMemory image_mem[3], host_mem;
static VkImageView view[3];
static VkBuffer staging;
static unsigned char *pixels;
static prg_flow flow;

#define CHECK(call) do { VkResult res_ = (call); if (res_ != VK_SUCCESS) { \
    fprintf(stderr, "line %d: %s failed (%d)\n", __LINE__, #call, (int)res_); exit(1); \
} } while (0)

static VkDeviceMemory allocate(VkMemoryRequirements r, VkMemoryPropertyFlags flags) {
    VkPhysicalDeviceMemoryProperties m;
    vkGetPhysicalDeviceMemoryProperties(gpu, &m);
    for (uint32_t i = 0; i < m.memoryTypeCount; ++i) {
        if (!(r.memoryTypeBits & (1u << i)) || (m.memoryTypes[i].propertyFlags & flags) != flags) continue;
        VkMemoryAllocateInfo info = {.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,
            .allocationSize = r.size, .memoryTypeIndex = i};
        VkDeviceMemory mem;
        CHECK(vkAllocateMemory(device, &info, NULL, &mem));
        return mem;
    }
    fprintf(stderr, "missing Vulkan memory type for flags %u\n", flags);
    exit(1);
}

static void resources(void) {
    VkMemoryRequirements r;
    for (int i = 0; i < 3; ++i) {
        VkImageCreateInfo ci = {.sType = VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO,
            .imageType = VK_IMAGE_TYPE_2D, .format = VK_FORMAT_R8G8B8A8_UNORM,
            .extent = {W,H,1}, .mipLevels = 1, .arrayLayers = 1, .samples = VK_SAMPLE_COUNT_1_BIT,
            .tiling = VK_IMAGE_TILING_OPTIMAL, .usage = VK_IMAGE_USAGE_SAMPLED_BIT |
                VK_IMAGE_USAGE_STORAGE_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT};
        CHECK(vkCreateImage(device, &ci, NULL, &image[i]));
        vkGetImageMemoryRequirements(device, image[i], &r);
        image_mem[i] = allocate(r, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);
        CHECK(vkBindImageMemory(device, image[i], image_mem[i], 0));
        VkImageViewCreateInfo vi = {.sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,
            .image = image[i], .viewType = VK_IMAGE_VIEW_TYPE_2D, .format = ci.format,
            .subresourceRange = color_range};
        CHECK(vkCreateImageView(device, &vi, NULL, &view[i]));
    }
    VkBufferCreateInfo bi = {.sType = VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = 3 * BYTES,
        .usage = VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT};
    CHECK(vkCreateBuffer(device, &bi, NULL, &staging));
    vkGetBufferMemoryRequirements(device, staging, &r);
    host_mem = allocate(r, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
    CHECK(vkBindBufferMemory(device, staging, host_mem, 0));
    void *mapped;
    CHECK(vkMapMemory(device, host_mem, 0, VK_WHOLE_SIZE, 0, &mapped));
    pixels = mapped;
}

static void transition(int i, VkImageLayout old, VkImageLayout next, VkPipelineStageFlags src,
                       VkPipelineStageFlags dst, VkAccessFlags before, VkAccessFlags after) {
    VkImageMemoryBarrier b = {.sType = VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER,
        .srcAccessMask = before, .dstAccessMask = after, .oldLayout = old, .newLayout = next,
        .srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED, .dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
        .image = image[i], .subresourceRange = color_range};
    vkCmdPipelineBarrier(cmd, src, dst, 0, 0, NULL, 0, NULL, 1, &b);
}

static void run(unsigned current) {
    VkCommandBufferBeginInfo begin = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO,
        .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
    CHECK(vkResetCommandBuffer(cmd, 0));
    CHECK(vkBeginCommandBuffer(cmd, &begin));
    const VkPipelineStageFlags transfer = VK_PIPELINE_STAGE_TRANSFER_BIT, compute = VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT;
    VkBufferImageCopy copy = {.imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT,0,0,1}, .imageExtent = {W,H,1}};
    // Each test has completed its fence, so discard all old image contents.
    for (int i = 0; i < 2; ++i) {
        copy.bufferOffset = i * BYTES;
        transition(i, VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,
                   VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, transfer, 0, VK_ACCESS_TRANSFER_WRITE_BIT);
        vkCmdCopyBufferToImage(cmd, staging, image[i], VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, 1, &copy);
        transition(i, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, VK_IMAGE_LAYOUT_GENERAL,
                   transfer, compute, VK_ACCESS_TRANSFER_WRITE_BIT, VK_ACCESS_SHADER_READ_BIT);
    }
    transition(2, VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_GENERAL,
               VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, compute, 0, VK_ACCESS_SHADER_WRITE_BIT);
    prg_flow_run(&flow, cmd, current);
    transition(2, VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,
               compute, transfer, VK_ACCESS_SHADER_WRITE_BIT, VK_ACCESS_TRANSFER_READ_BIT);
    copy.bufferOffset = 2 * BYTES;
    vkCmdCopyImageToBuffer(cmd, image[2], VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, staging, 1, &copy);
    VkMemoryBarrier readback = {.sType = VK_STRUCTURE_TYPE_MEMORY_BARRIER,
        .srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT, .dstAccessMask = VK_ACCESS_HOST_READ_BIT};
    vkCmdPipelineBarrier(cmd, transfer, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &readback, 0, NULL, 0, NULL);
    CHECK(vkEndCommandBuffer(cmd));
    VkSubmitInfo submit = {.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cmd};
    CHECK(vkResetFences(device, 1, &done));
    CHECK(vkQueueSubmit(queue, 1, &submit, done));
    CHECK(vkWaitForFences(device, 1, &done, VK_TRUE, UINT64_C(15000000000)));
}

// A stationary marker covers the top edge. The texture below it moves
// exactly eight pixels, so a true midpoint is four pixels from either end.
static void scene(unsigned char *out, int dx) {
    for (int y = 0; y < H; ++y) for (int x = 0; x < W; ++x) {
        int u = x - (y < 12 ? 0 : dx);
        *out++ = (unsigned char)(13*u+5);
        *out++ = (unsigned char)(29*u+11);
        *out++ = (unsigned char)(5*u+11*y+7);
        *out++ = 255;
    }
}

static void equal_bytes(const unsigned char *a, const unsigned char *b, int n, const char *test) {
    for (int i = 0; i < n; ++i) if (a[i] != b[i]) {
        fprintf(stderr, "%s byte %d: got %u, wanted %u\n", test, i, a[i], b[i]);
        exit(1);
    }
}

static void cases(void) {
    unsigned char *a = pixels, *b = pixels+BYTES, *out = pixels+2*BYTES;
    static unsigned char mid[BYTES];
    scene(a, 0); scene(b, 0);
    run(1);
    equal_bytes(out, b, BYTES, "static odd extent");
    for (unsigned pass = 0; pass < 2; ++pass) {
        unsigned cur = 1u - pass;
        scene(pixels + cur*BYTES, 8*(int)(pass+1));
        scene(mid, 8*(int)pass+4);
        run(cur);
        equal_bytes(out, mid, 12*W*4, "stationary marker");
        int good = 0, n = 0;
        for (int y = 32; y < H-24; ++y) for (int x = 24; x < W-24; ++x) {
            int i = (W*y+x)*4;
            int err = 0;
            for (int k = 0; k < 3; ++k) err += abs(out[i+k]-mid[i+k]);
            good += err <= 3;
            ++n;
        }
        printf("interpolation current=%u, midpoint within one RGB step %d/%d\n", cur, good, n);
        if (good*100 < n*95) { fprintf(stderr,"incorrect midpoint\n"); exit(1); }
    }
    memset(a, 0, BYTES); memset(b, 255, BYTES);
    for (int i = 3; i < BYTES; i += 4) a[i] = 255;
    run(1);
    equal_bytes(out, b, BYTES, "cut to white");
    run(0);
    equal_bytes(out, a, BYTES, "cut to black");
}

int main(void) {
    VkApplicationInfo app = {.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO, .apiVersion = VK_API_VERSION_1_1};
    VkInstanceCreateInfo ici = {.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &app};
    VkInstance instance;
    CHECK(vkCreateInstance(&ici,NULL,&instance));
    uint32_t n = 1;
    VkResult r = vkEnumeratePhysicalDevices(instance,&n,&gpu);
    if (!n || (r != VK_SUCCESS && r != VK_INCOMPLETE)) { fprintf(stderr,"No Vulkan device\n"); return 1; }
    vkGetPhysicalDeviceQueueFamilyProperties(gpu,&n,NULL);
    VkQueueFamilyProperties *families = calloc(n,sizeof *families);
    if (!families) return 1;
    vkGetPhysicalDeviceQueueFamilyProperties(gpu,&n,families);
    uint32_t q = 0;
    while (q < n && !(families[q].queueFlags & VK_QUEUE_COMPUTE_BIT)) ++q;
    free(families);
    if (q == n) { fprintf(stderr,"No compute queue\n"); return 1; }
    float priority = 1.0f;
    VkDeviceQueueCreateInfo qi = {.sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,
        .queueFamilyIndex = q, .queueCount = 1, .pQueuePriorities = &priority};
    VkDeviceCreateInfo di = {.sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,
        .queueCreateInfoCount = 1, .pQueueCreateInfos = &qi};
    CHECK(vkCreateDevice(gpu,&di,NULL,&device));
    vkGetDeviceQueue(device,q,0,&queue);
    VkCommandPool pool;
    VkCommandPoolCreateInfo pi = {.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,
        .flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT, .queueFamilyIndex = q};
    CHECK(vkCreateCommandPool(device,&pi,NULL,&pool));
    VkCommandBufferAllocateInfo ai = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,
        .commandPool = pool, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1};
    CHECK(vkAllocateCommandBuffers(device,&ai,&cmd));
    VkFenceCreateInfo fi = {.sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    CHECK(vkCreateFence(device,&fi,NULL,&done));
    resources();
    if (!prg_flow_init(&flow,gpu,device,(VkExtent2D){W,H},view[0],view[1],view[2])) {
        fprintf(stderr,"prg_flow_init failed\n");
        return 1;
    }
    cases();
    prg_flow_free(&flow, device);
    vkUnmapMemory(device,host_mem);
    vkDestroyBuffer(device,staging,NULL);
    vkFreeMemory(device,host_mem,NULL);
    for (int i = 0; i < 3; ++i) {
        vkDestroyImageView(device,view[i],NULL);
        vkDestroyImage(device,image[i],NULL);
        vkFreeMemory(device,image_mem[i],NULL);
    }
    vkDestroyFence(device,done,NULL);
    vkDestroyCommandPool(device,pool,NULL);
    vkDestroyDevice(device,NULL);
    vkDestroyInstance(instance,NULL);
    puts("PASS: Vulkan FG odd edges, static HUD, true midpoint, scene cuts and both history slots");
    return 0;
}
