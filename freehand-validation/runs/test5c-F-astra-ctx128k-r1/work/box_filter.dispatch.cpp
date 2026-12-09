     1	/*M///////////////////////////////////////////////////////////////////////////////////////
     2	//
     3	//  IMPORTANT: READ BEFORE DOWNLOADING, COPYING, INSTALLING OR USING.
     4	//
     5	//  By downloading, copying, installing or using the software you agree to this license.
     6	//  If you do not agree to this license, do not download, install,
     7	//  copy or use the software.
     8	//
     9	//
    10	//                           License Agreement
    11	//                For Open Source Computer Vision Library
    12	//
    13	// Copyright (C) 2000-2008, 2018, Intel Corporation, all rights reserved.
    14	// Copyright (C) 2009, Willow Garage Inc., all rights reserved.
    15	// Copyright (C) 2014-2015, Itseez Inc., all rights reserved.
    16	// Copyright (C) 2025, Advanced Micro Devices, all rights reserved.
    17	// Third party copyrights are property of their respective owners.
    18	//
    19	// Redistribution and use in source and binary forms, with or without modification,
    20	// are permitted provided that the following conditions are met:
    21	//
    22	//   * Redistribution's of source code must retain the above copyright notice,
    23	//     this list of conditions and the following disclaimer.
    24	//
    25	//   * Redistribution's in binary form must reproduce the above copyright notice,
    26	//     this list of conditions and the following disclaimer in the documentation
    27	//     and/or other materials provided with the distribution.
    28	//
    29	//   * The name of the copyright holders may not be used to endorse or promote products
    30	//     derived from this software without specific prior written permission.
    31	//
    32	// This software is provided by the copyright holders and contributors "as is" and
    33	// any express or implied warranties, including, but not limited to, the implied
    34	// warranties of merchantability and fitness for a particular purpose are disclaimed.
    35	// In no event shall the Intel Corporation or contributors be liable for any direct,
    36	// indirect, incidental, special, exemplary, or consequential damages
    37	// (including, but not limited to, procurement of substitute goods or services;
    38	// loss of use, data, or profits; or business interruption) however caused
    39	// and on any theory of liability, whether in contract, strict liability,
    40	// or tort (including negligence or otherwise) arising in any way out of
    41	// the use of this software, even if advised of the possibility of such damage.
    42	//
    43	//M*/
    44	
    45	#include "precomp.hpp"
    46	
    47	#include <vector>
    48	
    49	#include "opencv2/core/hal/intrin.hpp"
    50	#include "opencl_kernels_imgproc.hpp"
    51	
    52	#include "box_filter.simd.hpp"
    53	#include "box_filter.simd_declarations.hpp" // defines CV_CPU_DISPATCH_MODES_ALL=AVX2,...,BASELINE based on CMakeLists.txt content
    54	
    55	
    56	namespace cv {
    57	
    58	#ifdef HAVE_OPENCL
    59	
    60	static bool ocl_boxFilter3x3_8UC1( InputArray _src, OutputArray _dst, int ddepth,
    61	                                   Size ksize, Point anchor, int borderType, bool normalize )
    62	{
    63	    int type = _src.type(), sdepth = CV_MAT_DEPTH(type), cn = CV_MAT_CN(type);
    64	
    65	    if (ddepth < 0)
    66	        ddepth = sdepth;
    67	
    68	    if (anchor.x < 0)
    69	        anchor.x = ksize.width / 2;
    70	    if (anchor.y < 0)
    71	        anchor.y = ksize.height / 2;
    72	
    73	    if ( !(type == CV_8UC1 && ddepth == CV_8U && !_src.isSubmatrix() &&
    74	         (_src.offset() == 0) && (_src.step() % 4 == 0) &&
    75	         (_src.cols() % 16 == 0) && (_src.rows() % 2 == 0) &&
    76	         (anchor.x == 1) && (anchor.y == 1) &&
    77	         (ksize.width == 3) && (ksize.height == 3)) )
    78	        return false;
    79	
    80	    float alpha = 1.0f / (ksize.height * ksize.width);
    81	    Size size = _src.size();
    82	    size_t globalsize[2] = { 0, 0 };
    83	    size_t localsize[2] = { 0, 0 };
    84	    const char * const borderMap[] = { "BORDER_CONSTANT", "BORDER_REPLICATE", "BORDER_REFLECT", 0, "BORDER_REFLECT_101" };
    85	
    86	    globalsize[0] = size.width / 16;
    87	    globalsize[1] = size.height / 2;
    88	
    89	    char build_opts[1024];
    90	    snprintf(build_opts, sizeof(build_opts), "-D %s %s", borderMap[borderType], normalize ? "-D NORMALIZE" : "");
    91	
    92	    ocl::Kernel kernel("boxFilter3x3_8UC1_cols16_rows2", cv::ocl::imgproc::boxFilter3x3_oclsrc, build_opts);
    93	    if (kernel.empty())
    94	        return false;
    95	
    96	    UMat src = _src.getUMat();
    97	    _dst.create(size, CV_MAKETYPE(ddepth, cn));
    98	    if (!(_dst.offset() == 0 && _dst.step() % 4 == 0))
    99	        return false;
   100	    UMat dst = _dst.getUMat();
   101	
   102	    int idxArg = kernel.set(0, ocl::KernelArg::PtrReadOnly(src));
   103	    idxArg = kernel.set(idxArg, (int)src.step);
   104	    idxArg = kernel.set(idxArg, ocl::KernelArg::PtrWriteOnly(dst));
   105	    idxArg = kernel.set(idxArg, (int)dst.step);
   106	    idxArg = kernel.set(idxArg, (int)dst.rows);
   107	    idxArg = kernel.set(idxArg, (int)dst.cols);
   108	    if (normalize)
   109	        idxArg = kernel.set(idxArg, (float)alpha);
   110	
   111	    return kernel.run(2, globalsize, (localsize[0] == 0) ? NULL : localsize, false);
   112	}
   113	
   114	static bool ocl_boxFilter( InputArray _src, OutputArray _dst, int ddepth,
   115	                           Size ksize, Point anchor, int borderType, bool normalize, bool sqr = false )
   116	{
   117	    const ocl::Device & dev = ocl::Device::getDefault();
   118	    int type = _src.type(), sdepth = CV_MAT_DEPTH(type), cn = CV_MAT_CN(type), esz = CV_ELEM_SIZE(type);
   119	    bool doubleSupport = dev.doubleFPConfig() > 0;
   120	
   121	    if (ddepth < 0)
   122	        ddepth = sdepth;
   123	
   124	    if (cn > 4 || (!doubleSupport && (sdepth == CV_64F || ddepth == CV_64F)) ||
   125	        _src.offset() % esz != 0 || _src.step() % esz != 0)
   126	        return false;
   127	
   128	    if (anchor.x < 0)
   129	        anchor.x = ksize.width / 2;
   130	    if (anchor.y < 0)
   131	        anchor.y = ksize.height / 2;
   132	
   133	    int computeUnits = ocl::Device::getDefault().maxComputeUnits();
   134	    float alpha = 1.0f / (ksize.height * ksize.width);
   135	    Size size = _src.size(), wholeSize;
   136	    bool isolated = (borderType & BORDER_ISOLATED) != 0;
   137	    borderType &= ~BORDER_ISOLATED;
   138	    int wdepth = std::max(CV_32F, std::max(ddepth, sdepth)),
   139	        wtype = CV_MAKE_TYPE(wdepth, cn), dtype = CV_MAKE_TYPE(ddepth, cn);
   140	
   141	    const char * const borderMap[] = { "BORDER_CONSTANT", "BORDER_REPLICATE", "BORDER_REFLECT", 0, "BORDER_REFLECT_101" };
   142	    size_t globalsize[2] = { (size_t)size.width, (size_t)size.height };
   143	    size_t localsize_general[2] = { 0, 1 }, * localsize = NULL;
   144	
   145	    UMat src = _src.getUMat();
   146	    if (!isolated)
   147	    {
   148	        Point ofs;
   149	        src.locateROI(wholeSize, ofs);
   150	    }
   151	
   152	    int h = isolated ? size.height : wholeSize.height;
   153	    int w = isolated ? size.width : wholeSize.width;
   154	
   155	    size_t maxWorkItemSizes[32];
   156	    ocl::Device::getDefault().maxWorkItemSizes(maxWorkItemSizes);
   157	    int tryWorkItems = (int)maxWorkItemSizes[0];
   158	
   159	    ocl::Kernel kernel;
   160	
   161	    // Odd sizes select one pixel per work item inside filterSmall. That path was
   162	    // slower than the general kernel, so require an even width and height.
   163	    if ((dev.isIntel() || dev.isAMD() || dev.isNVidia()) &&
   164	        !(dev.type() & ocl::Device::TYPE_CPU) &&
   165	        (size.width % 2 == 0 && size.height % 2 == 0) &&
   166	        ((ksize.width < 5 && ksize.height < 5 && esz <= 4) ||
   167	         (ksize.width == 5 && ksize.height == 5 && cn == 1)))
   168	    {
   169	        if (w < ksize.width || h < ksize.height)
   170	            return false;
   171	
   172	        // Figure out what vector size to use for loading the pixels.
   173	        int pxLoadNumPixels = cn != 1 || size.width % 4 ? 1 : 4;
   174	        int pxLoadVecSize = cn * pxLoadNumPixels;
   175	
   176	        // Figure out how many pixels per work item to compute in X and Y
   177	        // directions.  Too many and we run out of registers.
   178	        int pxPerWorkItemX = 1, pxPerWorkItemY = 1;
   179	        if (cn <= 2 && ksize.width <= 4 && ksize.height <= 4)
   180	        {
   181	            pxPerWorkItemX = size.width % 8 ? size.width % 4 ? size.width % 2 ? 1 : 2 : 4 : 8;
   182	            pxPerWorkItemY = size.height % 2 ? 1 : 2;
   183	        }
   184	        else if (cn < 4 || (ksize.width <= 4 && ksize.height <= 4))
   185	        {
   186	            pxPerWorkItemX = size.width % 2 ? 1 : 2;
   187	            pxPerWorkItemY = size.height % 2 ? 1 : 2;
   188	        }
   189	        globalsize[0] = size.width / pxPerWorkItemX;
   190	        globalsize[1] = size.height / pxPerWorkItemY;
   191	
   192	        // Need some padding in the private array for pixels
   193	        int privDataWidth = roundUp(pxPerWorkItemX + ksize.width - 1, pxLoadNumPixels);
   194	
   195	        // Make the global size a nice round number so the runtime can pick
   196	        // from reasonable choices for the workgroup size
   197	        const int wgRound = 256;
   198	        globalsize[0] = roundUp(globalsize[0], wgRound);
   199	
   200	        char build_options[1024], cvt[2][50];
   201	        snprintf(build_options, sizeof(build_options), "-D cn=%d "
   202	                "-D ANCHOR_X=%d -D ANCHOR_Y=%d -D KERNEL_SIZE_X=%d -D KERNEL_SIZE_Y=%d "
   203	                "-D PX_LOAD_VEC_SIZE=%d -D PX_LOAD_NUM_PX=%d "
   204	                "-D PX_PER_WI_X=%d -D PX_PER_WI_Y=%d -D PRIV_DATA_WIDTH=%d -D %s -D %s "
   205	                "-D PX_LOAD_X_ITERATIONS=%d -D PX_LOAD_Y_ITERATIONS=%d "
   206	                "-D srcT=%s -D srcT1=%s -D dstT=%s -D dstT1=%s -D WT=%s -D WT1=%s "
   207	                "-D convertToWT=%s -D convertToDstT=%s%s%s -D PX_LOAD_FLOAT_VEC_CONV=convert_%s -D OP_BOX_FILTER",
   208	                cn, anchor.x, anchor.y, ksize.width, ksize.height,
   209	                pxLoadVecSize, pxLoadNumPixels,
   210	                pxPerWorkItemX, pxPerWorkItemY, privDataWidth, borderMap[borderType],
   211	                isolated ? "BORDER_ISOLATED" : "NO_BORDER_ISOLATED",
   212	                privDataWidth / pxLoadNumPixels, pxPerWorkItemY + ksize.height - 1,
   213	                ocl::typeToStr(type), ocl::typeToStr(sdepth), ocl::typeToStr(dtype),
   214	                ocl::typeToStr(ddepth), ocl::typeToStr(wtype), ocl::typeToStr(wdepth),
   215	                ocl::convertTypeStr(sdepth, wdepth, cn, cvt[0], sizeof(cvt[0])),
   216	                ocl::convertTypeStr(wdepth, ddepth, cn, cvt[1], sizeof(cvt[1])),
   217	                normalize ? " -D NORMALIZE" : "", sqr ? " -D SQR" : "",
   218	                ocl::typeToStr(CV_MAKE_TYPE(wdepth, pxLoadVecSize)) //PX_LOAD_FLOAT_VEC_CONV
   219	                );
   220	
   221	
   222	        if (!kernel.create("filterSmall", cv::ocl::imgproc::filterSmall_oclsrc, build_options))
   223	            return false;
   224	    }
   225	    else
   226	    {
   227	        localsize = localsize_general;
   228	        for ( ; ; )
   229	        {
   230	            int BLOCK_SIZE_X = tryWorkItems, BLOCK_SIZE_Y = std::min(ksize.height * 10, size.height);
   231	
   232	            while (BLOCK_SIZE_X > 32 && BLOCK_SIZE_X >= ksize.width * 2 && BLOCK_SIZE_X > size.width * 2)
   233	                BLOCK_SIZE_X /= 2;
   234	            while (BLOCK_SIZE_Y < BLOCK_SIZE_X / 8 && BLOCK_SIZE_Y * computeUnits * 32 < size.height)
   235	                BLOCK_SIZE_Y *= 2;
   236	
   237	            if (ksize.width > BLOCK_SIZE_X || w < ksize.width || h < ksize.height)
   238	                return false;
   239	
   240	            char cvt[2][50];
   241	            String opts = format("-D LOCAL_SIZE_X=%d -D BLOCK_SIZE_Y=%d -D ST=%s -D DT=%s -D WT=%s -D convertToDT=%s -D convertToWT=%s"
   242	                                 " -D ANCHOR_X=%d -D ANCHOR_Y=%d -D KERNEL_SIZE_X=%d -D KERNEL_SIZE_Y=%d -D %s%s%s%s%s"
   243	                                 " -D ST1=%s -D DT1=%s -D cn=%d",
   244	                                 BLOCK_SIZE_X, BLOCK_SIZE_Y, ocl::typeToStr(type), ocl::typeToStr(CV_MAKE_TYPE(ddepth, cn)),
   245	                                 ocl::typeToStr(CV_MAKE_TYPE(wdepth, cn)),
   246	                                 ocl::convertTypeStr(wdepth, ddepth, cn, cvt[0], sizeof(cvt[0])),
   247	                                 ocl::convertTypeStr(sdepth, wdepth, cn, cvt[1], sizeof(cvt[1])),
   248	                                 anchor.x, anchor.y, ksize.width, ksize.height, borderMap[borderType],
   249	                                 isolated ? " -D BORDER_ISOLATED" : "", doubleSupport ? " -D DOUBLE_SUPPORT" : "",
   250	                                 normalize ? " -D NORMALIZE" : "", sqr ? " -D SQR" : "",
   251	                                 ocl::typeToStr(sdepth), ocl::typeToStr(ddepth), cn);
   252	
   253	            localsize[0] = BLOCK_SIZE_X;
   254	            globalsize[0] = divUp(size.width, BLOCK_SIZE_X - (ksize.width - 1)) * BLOCK_SIZE_X;
   255	            globalsize[1] = divUp(size.height, BLOCK_SIZE_Y);
   256	
   257	            kernel.create("boxFilter", cv::ocl::imgproc::boxFilter_oclsrc, opts);
   258	            if (kernel.empty())
   259	                return false;
   260	
   261	            size_t kernelWorkGroupSize = kernel.workGroupSize();
   262	            if (localsize[0] <= kernelWorkGroupSize)
   263	                break;
   264	            if (BLOCK_SIZE_X < (int)kernelWorkGroupSize)
   265	                return false;
   266	
   267	            tryWorkItems = (int)kernelWorkGroupSize;
   268	        }
   269	    }
   270	
   271	    _dst.create(size, CV_MAKETYPE(ddepth, cn));
   272	    UMat dst = _dst.getUMat();
   273	
   274	    int idxArg = kernel.set(0, ocl::KernelArg::PtrReadOnly(src));
   275	    idxArg = kernel.set(idxArg, (int)src.step);
   276	    int srcOffsetX = (int)((src.offset % src.step) / src.elemSize());
   277	    int srcOffsetY = (int)(src.offset / src.step);
   278	    int srcEndX = isolated ? srcOffsetX + size.width : wholeSize.width;
   279	    int srcEndY = isolated ? srcOffsetY + size.height : wholeSize.height;
   280	    idxArg = kernel.set(idxArg, srcOffsetX);
   281	    idxArg = kernel.set(idxArg, srcOffsetY);
   282	    idxArg = kernel.set(idxArg, srcEndX);
   283	    idxArg = kernel.set(idxArg, srcEndY);
   284	    idxArg = kernel.set(idxArg, ocl::KernelArg::WriteOnly(dst));
   285	    if (normalize)
   286	        idxArg = kernel.set(idxArg, (float)alpha);
   287	
   288	    return kernel.run(2, globalsize, localsize, false);
   289	}
   290	
   291	#endif
   292	
   293	Ptr<BaseRowFilter> getRowSumFilter(int srcType, int sumType, int ksize, int anchor)
   294	{
   295	    CV_INSTRUMENT_REGION();
   296	
   297	    CV_CPU_DISPATCH(getRowSumFilter, (srcType, sumType, ksize, anchor),
   298	        CV_CPU_DISPATCH_MODES_ALL);
   299	}
   300	
   301	
   302	Ptr<BaseColumnFilter> getColumnSumFilter(int sumType, int dstType, int ksize, int anchor, double scale)
   303	{
   304	    CV_INSTRUMENT_REGION();
   305	
   306	    CV_CPU_DISPATCH(getColumnSumFilter, (sumType, dstType, ksize, anchor, scale),
   307	        CV_CPU_DISPATCH_MODES_ALL);
   308	}
   309	
   310	Ptr<BaseRowColumnFilter> getRowColumnSumFilter(int srcType, int dstType, int ksize, double scale)
   311	{
   312	    CV_INSTRUMENT_REGION();
   313	
   314	    CV_CPU_DISPATCH(getRowColumnSumFilter, (srcType, dstType, ksize, scale),
   315	        CV_CPU_DISPATCH_MODES_ALL);
   316	}
   317	
   318	
   319	Ptr<FilterEngine> createBoxFilter(int srcType, int dstType, Size ksize,
   320	                                  Point anchor, bool normalize, int borderType)
   321	{
   322	    CV_INSTRUMENT_REGION();
   323	
   324	    CV_CPU_DISPATCH(createBoxFilter, (srcType, dstType, ksize, anchor, normalize, borderType),
   325	        CV_CPU_DISPATCH_MODES_ALL);
   326	}
   327	
   328	
   329	void boxFilter(InputArray _src, OutputArray _dst, int ddepth,
   330	               Size ksize, Point anchor,
   331	               bool normalize, int borderType)
   332	{
   333	    CV_INSTRUMENT_REGION();
   334	
   335	    CV_Assert(!_src.empty());
   336	    CV_Assert(ksize.width > 0 && ksize.height > 0);
   337	
   338	    CV_OCL_RUN(_dst.isUMat() &&
   339	               (borderType == BORDER_REPLICATE || borderType == BORDER_CONSTANT ||
   340	                borderType == BORDER_REFLECT || borderType == BORDER_REFLECT_101),
   341	               ocl_boxFilter3x3_8UC1(_src, _dst, ddepth, ksize, anchor, borderType, normalize))
   342	
   343	    CV_OCL_RUN(_dst.isUMat(), ocl_boxFilter(_src, _dst, ddepth, ksize, anchor, borderType, normalize))
   344	
   345	    Mat src = _src.getMat();
   346	    int stype = src.type(), sdepth = CV_MAT_DEPTH(stype), cn = CV_MAT_CN(stype);
   347	    if( ddepth < 0 )
   348	        ddepth = sdepth;
   349	    _dst.create( src.size(), CV_MAKETYPE(ddepth, cn) );
   350	    Mat dst = _dst.getMat();
   351	    if( borderType != BORDER_CONSTANT && normalize && (borderType & BORDER_ISOLATED) != 0 )
   352	    {
   353	        if( src.rows == 1 )
   354	            ksize.height = 1;
   355	        if( src.cols == 1 )
   356	            ksize.width = 1;
   357	    }
   358	
   359	    Point ofs;
   360	    Size wsz(src.cols, src.rows);
   361	    if(!(borderType&BORDER_ISOLATED))
   362	        src.locateROI( wsz, ofs );
   363	
   364	    CALL_HAL(boxFilter, cv_hal_boxFilter, src.ptr(), src.step, dst.ptr(), dst.step, src.cols, src.rows, sdepth, ddepth, cn,
   365	             ofs.x, ofs.y, wsz.width - src.cols - ofs.x, wsz.height - src.rows - ofs.y, ksize.width, ksize.height,
   366	             anchor.x, anchor.y, normalize, borderType&~BORDER_ISOLATED);
   367	
   368	    borderType = (borderType&~BORDER_ISOLATED);
   369	
   370	    if(sdepth >= CV_32F && src.type() == dst.type() && (ksize.height <= 5 && ksize.width <= 5))
   371	    {
   372	        CV_CPU_DISPATCH(blockSum, (src, dst, ksize, anchor, wsz, ofs, normalize, borderType),
   373	            CV_CPU_DISPATCH_MODES_ALL);
   374	        return;
   375	    }
   376	
   377	    Ptr<FilterEngine> f = createBoxFilter( src.type(), dst.type(),
   378	                        ksize, anchor, normalize, borderType );
   379	
   380	    f->apply( src, dst, wsz, ofs );
   381	}
   382	
   383	
   384	void blur(InputArray src, OutputArray dst,
   385	          Size ksize, Point anchor, int borderType)
   386	{
   387	    CV_INSTRUMENT_REGION();
   388	
   389	    boxFilter( src, dst, -1, ksize, anchor, true, borderType );
   390	}
   391	
   392	
   393	/****************************************************************************************\
   394	                                    Squared Box Filter
   395	\****************************************************************************************/
   396	
   397	static Ptr<BaseRowFilter> getSqrRowSumFilter(int srcType, int sumType, int ksize, int anchor)
   398	{
   399	    CV_INSTRUMENT_REGION();
   400	
   401	    CV_CPU_DISPATCH(getSqrRowSumFilter, (srcType, sumType, ksize, anchor),
   402	        CV_CPU_DISPATCH_MODES_ALL);
   403	}
   404	
   405	void sqrBoxFilter(InputArray _src, OutputArray _dst, int ddepth,
   406	                  Size ksize, Point anchor,
   407	                  bool normalize, int borderType)
   408	{
   409	    CV_INSTRUMENT_REGION();
   410	
   411	    CV_Assert(!_src.empty());
   412	
   413	    int srcType = _src.type(), sdepth = CV_MAT_DEPTH(srcType), cn = CV_MAT_CN(srcType);
   414	    Size size = _src.size();
   415	
   416	    if( ddepth < 0 )
   417	        ddepth = sdepth < CV_32F ? CV_32F : CV_64F;
   418	
   419	    if( borderType != BORDER_CONSTANT && normalize )
   420	    {
   421	        if( size.height == 1 )
   422	            ksize.height = 1;
   423	        if( size.width == 1 )
   424	            ksize.width = 1;
   425	    }
   426	
   427	    CV_OCL_RUN(_dst.isUMat() && _src.dims() <= 2,
   428	               ocl_boxFilter(_src, _dst, ddepth, ksize, anchor, borderType, normalize, true))
   429	
   430	    int sumDepth = CV_64F;
   431	    if( sdepth == CV_8U )
   432	        sumDepth = CV_32S;
   433	    int sumType = CV_MAKETYPE( sumDepth, cn ), dstType = CV_MAKETYPE(ddepth, cn);
   434	
   435	    Mat src = _src.getMat();
   436	    _dst.create( size, dstType );
   437	    Mat dst = _dst.getMat();
   438	
   439	    Ptr<BaseRowFilter> rowFilter = getSqrRowSumFilter(srcType, sumType, ksize.width, anchor.x );
   440	    Ptr<BaseColumnFilter> columnFilter = getColumnSumFilter(sumType,
   441	                                                            dstType, ksize.height, anchor.y,
   442	                                                            normalize ? 1./(ksize.width*ksize.height) : 1);
   443	
   444	    Ptr<FilterEngine> f = makePtr<FilterEngine>(Ptr<BaseFilter>(), rowFilter, columnFilter, Ptr<BaseRowColumnFilter>(),
   445	                                                srcType, dstType, sumType, borderType );
   446	    Point ofs;
   447	    Size wsz(src.cols, src.rows);
   448	    src.locateROI( wsz, ofs );
   449	
   450	    f->apply( src, dst, wsz, ofs );
   451	}
   452	
   453	} // namespace
