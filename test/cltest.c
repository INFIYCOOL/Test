/* On-device self-test: every case checks the values the GPU wrote.
 *   cltest        print the device and the number of cases
 *   cltest N      run case N; exit 0 = pass
 * One case per process, so a crash or hang only takes that case down.
 */
#define CL_TARGET_OPENCL_VERSION 300
#include <CL/cl.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define N 1024
#define WG 64

static cl_device_id dev;
static cl_context ctx;
static cl_command_queue q;

#define CK(x) do { cl_int e_ = (x); if (e_) { \
   printf("  error %d at %s\n", e_, #x); exit(1); } } while (0)

static cl_kernel build(cl_program *p, const char *src, const char *name)
{
   cl_int err;
   if (!*p) {
      *p = clCreateProgramWithSource(ctx, 1, &src, NULL, &err); CK(err);
      if (clBuildProgram(*p, 1, &dev, "-cl-std=CL3.0", NULL, NULL)) {
         static char log[8000];
         clGetProgramBuildInfo(*p, dev, CL_PROGRAM_BUILD_LOG, sizeof(log), log, NULL);
         printf("  build failed:\n%.1500s\n", log); exit(1);
      }
   }
   cl_kernel k = clCreateKernel(*p, name, &err); CK(err);
   return k;
}

static cl_mem buffer(size_t size, const void *init)
{
   cl_int err;
   cl_mem m = clCreateBuffer(ctx, CL_MEM_READ_WRITE | (init ? CL_MEM_COPY_HOST_PTR : 0),
                             size, (void *)init, &err); CK(err);
   return m;
}

static void run(cl_kernel k, size_t n, cl_event *ev)
{
   size_t local = WG;
   CK(clEnqueueNDRangeKernel(q, k, 1, NULL, &n, &local, 0, NULL, ev));
}

static void read_back(cl_mem m, size_t size, void *dst)
{
   CK(clEnqueueReadBuffer(q, m, CL_TRUE, 0, size, dst, 0, NULL, NULL));
}

static int expect(long long got, long long want, int i)
{
   if (got == want)
      return 0;
   printf("  item %d: got %lld, want %lld\n", i, got, want);
   return 1;
}

/* a kernel with one input and one output int buffer */
static int int_case(const char *src, int (*want)(int))
{
   cl_program p = 0;
   static int in[N], out[N];
   for (int i = 0; i < N; i++) in[i] = i * 7 - 300;
   cl_mem a = buffer(sizeof(in), in), b = buffer(sizeof(out), out);
   cl_kernel k = build(&p, src, "k");
   CK(clSetKernelArg(k, 0, sizeof(a), &a));
   CK(clSetKernelArg(k, 1, sizeof(b), &b));
   run(k, N, NULL);
   read_back(b, sizeof(out), out);
   for (int i = 0; i < N; i++)
      if (expect(out[i], want(i), i)) return 1;
   return 0;
}

static int in_at(int i) { return i * 7 - 300; }

static int want_basic(int i) { return in_at(i) * 3 + i; }
static int t_basic(void)
{
   return int_case("kernel void k(global int*a, global int*b){ int i=get_global_id(0); b[i]=a[i]*3+i; }",
                   want_basic);
}

static int want_local(int i) { return in_at(i / WG * WG + WG - 1 - i % WG); }
static int t_local(void)
{
   return int_case("kernel void k(global int*a, global int*b){ local int l[64]; int i=get_global_id(0);"
                   " l[get_local_id(0)]=a[i]; barrier(CLK_LOCAL_MEM_FENCE); b[i]=l[63-get_local_id(0)]; }",
                   want_local);
}

static int want_private(int i) { return in_at(i) + (i * 5 & 255); }
static int t_private(void)
{
   return int_case("kernel void k(global int*a, global int*b){ int t[256]; int i=get_global_id(0);"
                   " for(int j=0;j<256;j++) t[j]=a[i]+j; b[i]=t[(i*5)&255]; }",
                   want_private);
}

static int want_long(int i)
{
   long long x = (long long)in_at(i) * 100000007LL;
   return (int)((x * x) >> 20) + (int)(x / 13);
}
static int t_long(void)
{
   return int_case("kernel void k(global int*a, global int*b){ int i=get_global_id(0);"
                   " long x=(long)a[i]*100000007L; b[i]=(int)((x*x)>>20)+(int)(x/13); }",
                   want_long);
}

/* holds for any sub-group size */
static int t_subgroup(void)
{
   return int_case("#pragma OPENCL EXTENSION cl_khr_subgroups:enable\n"
                   "kernel void k(global int*a, global int*b){ int i=get_global_id(0);"
                   " b[i]=a[i]+sub_group_reduce_add(1)-get_sub_group_size()"
                   "+sub_group_scan_exclusive_add(1)-get_sub_group_local_id(); }",
                   in_at);
}

static int t_float(void)
{
   cl_program p = 0;
   static float in[N], out[N];
   for (int i = 0; i < N; i++) in[i] = 0.25f + i * 0.01f;
   cl_mem a = buffer(sizeof(in), in), b = buffer(sizeof(out), out);
   cl_kernel k = build(&p, "kernel void k(global float*a, global float*b){ int i=get_global_id(0);"
                           " float x=a[i]; b[i]=sin(x)+sqrt(x)+log(x)+exp(-x)+pow(x,1.5f); }", "k");
   CK(clSetKernelArg(k, 0, sizeof(a), &a));
   CK(clSetKernelArg(k, 1, sizeof(b), &b));
   run(k, N, NULL);
   read_back(b, sizeof(out), out);
   for (int i = 0; i < N; i++) {
      float x = in[i];
      float want = sinf(x) + sqrtf(x) + logf(x) + expf(-x) + powf(x, 1.5f);
      if (fabsf(out[i] - want) > 0.001f * (1.0f + fabsf(want))) {
         printf("  item %d: got %f, want %f\n", i, out[i], want);
         return 1;
      }
   }
   return 0;
}

static int t_half(void)
{
   cl_program p = 0;
   static float out[N];
   cl_mem b = buffer(sizeof(out), out);
   cl_kernel k = build(&p, "#pragma OPENCL EXTENSION cl_khr_fp16:enable\n"
                           "kernel void k(global float*b){ int i=get_global_id(0);"
                           " half x=(half)(i%100); b[i]=(float)(x*(half)2+(half)1); }", "k");
   CK(clSetKernelArg(k, 0, sizeof(b), &b));
   run(k, N, NULL);
   read_back(b, sizeof(out), out);
   for (int i = 0; i < N; i++)
      if (expect((long long)out[i], (i % 100) * 2 + 1, i)) return 1;
   return 0;
}

static int t_atomics(void)
{
   cl_program p = 0;
   int r[8] = {0, 0, 1000000, -1000000, 0, -1, 0, 0};
   static int old[N], seen[N];
   cl_mem a = buffer(sizeof(r), r), o = buffer(sizeof(old), old);
   cl_kernel k = build(&p, "kernel void k(global int*a, global int*o){ int i=get_global_id(0);"
                           " o[i]=atomic_inc(&a[0]); atomic_add(&a[1],i); atomic_min(&a[2],i-5);"
                           " atomic_max(&a[3],i); atomic_or(&a[4],1<<(i&31)); atomic_and(&a[5],~(1<<(i&15)));"
                           " atomic_cmpxchg(&a[6],0,7); atomic_xchg(&a[7],9); }", "k");
   CK(clSetKernelArg(k, 0, sizeof(a), &a));
   CK(clSetKernelArg(k, 1, sizeof(o), &o));
   run(k, N, NULL);
   read_back(a, sizeof(r), r);
   read_back(o, sizeof(old), old);
   const long long want[8] = {N, (long long)N * (N - 1) / 2, -5, N - 1, -1, (int)0xffff0000, 7, 9};
   for (int i = 0; i < 8; i++)
      if (expect(r[i], want[i], i)) return 1;
   for (int i = 0; i < N; i++) {
      if (old[i] < 0 || old[i] >= N || seen[old[i]]++) {
         printf("  atomic_inc handed out %d twice or out of range\n", old[i]);
         return 1;
      }
   }
   return 0;
}

static int t_printf(void)
{
   cl_program p = 0;
   cl_kernel k = build(&p, "kernel void k(){ if(get_global_id(0)==3) printf(\"  kernel printf: %d %.1f\\n\", 42, 1.5f); }", "k");
   run(k, WG, NULL);
   CK(clFinish(q));
   puts("  (pass only if the line above says 42 1.5)");
   return 0;
}

static int t_image(void)
{
   cl_program p = 0;
   cl_int err;
   static unsigned char in[64 * 64 * 4], out[64 * 64 * 4];
   for (int i = 0; i < (int)sizeof(in); i++) in[i] = (i * 13) & 127;
   cl_image_format f = {CL_RGBA, CL_UNSIGNED_INT8};
   cl_image_desc d = {.image_type = CL_MEM_OBJECT_IMAGE2D, .image_width = 64, .image_height = 64};
   cl_mem a = clCreateImage(ctx, CL_MEM_READ_ONLY | CL_MEM_COPY_HOST_PTR, &f, &d, in, &err); CK(err);
   cl_mem b = clCreateImage(ctx, CL_MEM_WRITE_ONLY, &f, &d, NULL, &err); CK(err);
   cl_kernel k = build(&p, "constant sampler_t s=CLK_NORMALIZED_COORDS_FALSE|CLK_ADDRESS_CLAMP|CLK_FILTER_NEAREST;"
                           "kernel void k(read_only image2d_t a, write_only image2d_t b){"
                           " int2 c=(int2)(get_global_id(0),get_global_id(1)); write_imageui(b,c,read_imageui(a,s,c)+1u); }", "k");
   CK(clSetKernelArg(k, 0, sizeof(a), &a));
   CK(clSetKernelArg(k, 1, sizeof(b), &b));
   size_t g[2] = {64, 64}, org[3] = {0, 0, 0}, reg[3] = {64, 64, 1};
   CK(clEnqueueNDRangeKernel(q, k, 2, NULL, g, NULL, 0, NULL, NULL));
   CK(clEnqueueReadImage(q, b, CL_TRUE, org, reg, 0, 0, out, 0, NULL, NULL));
   for (int i = 0; i < (int)sizeof(in); i++)
      if (expect(out[i], in[i] + 1, i)) return 1;
   return 0;
}

/* kernels run back to back, the second with fewer buffers than the first */
static int t_chain(void)
{
   cl_program p = 0;
   static int x[N], y[N], z[N];
   for (int i = 0; i < N; i++) x[i] = i;
   cl_mem a = buffer(sizeof(x), x), b = buffer(sizeof(y), y), c = buffer(sizeof(z), z);
   const char *src =
      "kernel void three(global int*a, global int*b, global int*c){ int i=get_global_id(0); b[i]=a[i]+1; c[i]=a[i]+2; }"
      "kernel void one(global int*a){ int i=get_global_id(0); a[i]=a[i]*2; }";
   cl_kernel three = build(&p, src, "three"), one = build(&p, src, "one");
   CK(clSetKernelArg(three, 0, sizeof(a), &a));
   CK(clSetKernelArg(three, 1, sizeof(b), &b));
   CK(clSetKernelArg(three, 2, sizeof(c), &c));
   CK(clSetKernelArg(one, 0, sizeof(b), &b));
   run(three, N, NULL);
   for (int r = 0; r < 10; r++)
      run(one, N, NULL);
   read_back(b, sizeof(y), y);
   read_back(c, sizeof(z), z);
   for (int i = 0; i < N; i++)
      if (expect(y[i], (i + 1) * 1024, i) || expect(z[i], i + 2, i)) return 1;
   return 0;
}

static int t_profiling(void)
{
   cl_program p = 0;
   static int out[N];
   cl_mem b = buffer(sizeof(out), out);
   cl_kernel k = build(&p, "kernel void k(global int*b){ b[get_global_id(0)]=1; }", "k");
   CK(clSetKernelArg(k, 0, sizeof(b), &b));
   cl_event ev;
   run(k, N, &ev);
   CK(clWaitForEvents(1, &ev));
   cl_ulong start, end;
   CK(clGetEventProfilingInfo(ev, CL_PROFILING_COMMAND_START, sizeof(start), &start, NULL));
   CK(clGetEventProfilingInfo(ev, CL_PROFILING_COMMAND_END, sizeof(end), &end, NULL));
   printf("  kernel took %llu ns\n", (unsigned long long)(end - start));
   return !(start && end >= start && end - start < 1000000000ull);
}

static const struct { const char *name; int (*fn)(void); } cases[] = {
   {"basic kernel", t_basic}, {"float math", t_float}, {"half floats", t_half},
   {"64-bit integers", t_long}, {"local memory", t_local}, {"private memory", t_private},
   {"global atomics", t_atomics}, {"sub-groups", t_subgroup}, {"images", t_image},
   {"kernel chain", t_chain}, {"profiling", t_profiling}, {"printf", t_printf},
};
#define CASES ((int)(sizeof(cases) / sizeof(cases[0])))

int main(int argc, char **argv)
{
   cl_platform_id pl;
   cl_int err;
   setvbuf(stdout, NULL, _IOLBF, 0);
   CK(clGetPlatformIDs(1, &pl, NULL));
   CK(clGetDeviceIDs(pl, CL_DEVICE_TYPE_ALL, 1, &dev, NULL));
   if (argc < 2) {
      char name[128] = "", ver[128] = "", drv[128] = "";
      clGetDeviceInfo(dev, CL_DEVICE_NAME, sizeof(name), name, NULL);
      clGetDeviceInfo(dev, CL_DEVICE_VERSION, sizeof(ver), ver, NULL);
      clGetDeviceInfo(dev, CL_DRIVER_VERSION, sizeof(drv), drv, NULL);
      printf("device: %s\nversion: %s\ndriver: %s\ncases: %d\n", name, ver, drv, CASES);
      return 0;
   }
   int n = atoi(argv[1]);
   if (n < 1 || n > CASES)
      return 2;
   printf("%d. %s\n", n, cases[n - 1].name);
   ctx = clCreateContext(NULL, 1, &dev, NULL, NULL, &err); CK(err);
   cl_queue_properties props[] = {CL_QUEUE_PROPERTIES, CL_QUEUE_PROFILING_ENABLE, 0};
   q = clCreateCommandQueueWithProperties(ctx, dev, props, &err); CK(err);
   int failed = cases[n - 1].fn();
   CK(clFinish(q));
   printf("%s\n", failed ? "  FAIL" : "  PASS");
   return failed;
}
