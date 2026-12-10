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
    13	// Copyright (C) 2000-2008, Intel Corporation, all rights reserved.
    14	// Copyright (C) 2009, Willow Garage Inc., all rights reserved.
    15	// Copyright (C) 2025, Advanced Micro Devices, all rights reserved.
    16	// Third party copyrights are property of their respective owners.
    17	//
    18	// Redistribution and use in source and binary forms, with or without modification,
    19	// are permitted provided that the following conditions are met:
    20	//
    21	//   * Redistribution's of source code must retain the above copyright notice,
    22	//     this list of conditions and the following disclaimer.
    23	//
    24	//   * Redistribution's in binary form must reproduce the above copyright notice,
    25	//     this list of conditions and the following disclaimer in the documentation
    26	//     and/or other materials provided with the distribution.
    27	//
    28	//   * The name of the copyright holders may not be used to endorse or promote products
    29	//     derived from this software without specific prior written permission.
    30	//
    31	// This software is provided by the copyright holders and contributors "as is" and
    32	// any express or implied warranties, including, but not limited to, the implied
    33	// warranties of merchantability and fitness for a particular purpose are disclaimed.
    34	// In no event shall the Intel Corporation or contributors be liable for any direct,
    35	// indirect, incidental, special, exemplary, or consequential damages
    36	// (including, but not limited to, procurement of substitute goods or services;
    37	// loss of use, data, or profits; or business interruption) however caused
    38	// and on any theory of liability, whether in contract, strict liability,
    39	// or tort (including negligence or otherwise) arising in any way out of
    40	// the use of this software, even if advised of the possibility of such damage.
    41	//
    42	//M*/
    43	
    44	#include "precomp.hpp"
    45	#include "opencv2/core/hal/intrin.hpp"
    46	#include "filter.hpp"
    47	#include "opencv2/core/utils/tls.hpp"
    48	
    49	#include <cstddef>
    50	
    51	#if defined(CV_CPU_BASELINE_MODE)
    52	#if IPP_VERSION_X100 >= 710
    53	#define USE_IPP_SEP_FILTERS 1
    54	#else
    55	#undef USE_IPP_SEP_FILTERS
    56	#endif
    57	#endif
    58	
    59	
    60	/****************************************************************************************\
    61	                                    Base Image Filter
    62	\****************************************************************************************/
    63	
    64	namespace cv {
    65	CV_CPU_OPTIMIZATION_NAMESPACE_BEGIN
    66	// forward declarations
    67	int FilterEngine__start(FilterEngine& this_, const Size &_wholeSize, const Size &sz, const Point &ofs);
    68	int FilterEngine__proceed(FilterEngine& this_, const uchar* src, int srcstep, int count,
    69	                          uchar* dst, int dststep);
    70	void FilterEngine__apply(FilterEngine& this_, const Mat& src, Mat& dst, const Size& wsz, const Point& ofs);
    71	
    72	Ptr<BaseRowFilter> getLinearRowFilter(
    73	        int srcType, int bufType,
    74	        const Mat& kernel, int anchor,
    75	        int symmetryType);
    76	
    77	Ptr<BaseColumnFilter> getLinearColumnFilter(
    78	        int bufType, int dstType,
    79	        const Mat& kernel, int anchor,
    80	        int symmetryType, double delta,
    81	        int bits);
    82	
    83	Ptr<BaseFilter> getLinearFilter(
    84	        int srcType, int dstType,
    85	        const Mat& filter_kernel, Point anchor,
    86	        double delta, int bits);
    87	
    88	
    89	#ifndef CV_CPU_OPTIMIZATION_DECLARATIONS_ONLY
    90	
    91	#define VEC_ALIGN CV_MALLOC_ALIGN
    92	
    93	int FilterEngine__start(FilterEngine& this_, const Size &_wholeSize, const Size &sz, const Point &ofs)
    94	{
    95	    CV_INSTRUMENT_REGION();
    96	
    97	    int i, j;
    98	
    99	    this_.wholeSize = _wholeSize;
   100	    this_.roi = Rect(ofs, sz);
   101	    CV_Assert( this_.roi.x >= 0 && this_.roi.y >= 0 && this_.roi.width >= 0 && this_.roi.height >= 0 &&
   102	        this_.roi.x + this_.roi.width <= this_.wholeSize.width &&
   103	        this_.roi.y + this_.roi.height <= this_.wholeSize.height );
   104	
   105	    int esz = (int)getElemSize(this_.srcType);
   106	    int bufElemSize = (int)getElemSize(this_.bufType);
   107	    const uchar* constVal = !this_.constBorderValue.empty() ? &this_.constBorderValue[0] : 0;
   108	
   109	    int _maxBufRows = std::max(this_.ksize.height + 3,
   110	                               std::max(this_.anchor.y,
   111	                                        this_.ksize.height-this_.anchor.y-1)*2+1);
   112	
   113	    if (this_.maxWidth < this_.roi.width || _maxBufRows != (int)this_.rows.size() )
   114	    {
   115	        this_.rows.resize(_maxBufRows);
   116	        this_.maxWidth = std::max(this_.maxWidth, this_.roi.width);
   117	        int cn = CV_MAT_CN(this_.srcType);
   118	        this_.srcRow.resize(esz*(this_.maxWidth + this_.ksize.width - 1));
   119	        if (this_.columnBorderType == BORDER_CONSTANT)
   120	        {
   121	            CV_Assert(constVal != NULL);
   122	            this_.constBorderRow.resize(getElemSize(this_.bufType)*(this_.maxWidth + this_.ksize.width - 1 + VEC_ALIGN));
   123	            uchar *dst = alignPtr(&this_.constBorderRow[0], VEC_ALIGN);
   124	            int n = (int)this_.constBorderValue.size();
   125	            int N = (this_.maxWidth + this_.ksize.width - 1)*esz;
   126	            uchar *tdst = this_.isSeparable() ? &this_.srcRow[0] : dst;
   127	
   128	            for( i = 0; i < N; i += n )
   129	            {
   130	                n = std::min( n, N - i );
   131	                for(j = 0; j < n; j++)
   132	                    tdst[i+j] = constVal[j];
   133	            }
   134	
   135	            if (this_.isSeparable())
   136	                (*this_.rowFilter)(&this_.srcRow[0], dst, this_.maxWidth, cn);
   137	        }
   138	
   139	        int maxBufStep = bufElemSize*(int)alignSize(this_.maxWidth +
   140	            (!this_.isSeparable() ? this_.ksize.width - 1 : 0), VEC_ALIGN);
   141	        this_.ringBuf.resize(maxBufStep*this_.rows.size()+VEC_ALIGN);
   142	    }
   143	
   144	    // adjust bufstep so that the used part of the ring buffer stays compact in memory
   145	    this_.bufStep = bufElemSize*(int)alignSize(this_.roi.width + (!this_.isSeparable() ? this_.ksize.width - 1 : 0), VEC_ALIGN);
   146	
   147	    this_.dx1 = std::max(this_.anchor.x - this_.roi.x, 0);
   148	    this_.dx2 = std::max(this_.ksize.width - this_.anchor.x - 1 + this_.roi.x + this_.roi.width - this_.wholeSize.width, 0);
   149	
   150	    // recompute border tables
   151	    if (this_.dx1 > 0 || this_.dx2 > 0)
   152	    {
   153	        if (this_.rowBorderType == BORDER_CONSTANT )
   154	        {
   155	            CV_Assert(constVal != NULL);
   156	            int nr = this_.isSeparable() ? 1 : (int)this_.rows.size();
   157	            for( i = 0; i < nr; i++ )
   158	            {
   159	                uchar* dst = this_.isSeparable() ? &this_.srcRow[0] : alignPtr(&this_.ringBuf[0], VEC_ALIGN) + this_.bufStep*i;
   160	                memcpy(dst, constVal, this_.dx1*esz);
   161	                memcpy(dst + (this_.roi.width + this_.ksize.width - 1 - this_.dx2)*esz, constVal, this_.dx2*esz);
   162	            }
   163	        }
   164	        else
   165	        {
   166	            int xofs1 = std::min(this_.roi.x, this_.anchor.x) - this_.roi.x;
   167	
   168	            int btab_esz = this_.borderElemSize, wholeWidth = this_.wholeSize.width;
   169	            int* btab = (int*)&this_.borderTab[0];
   170	
   171	            for( i = 0; i < this_.dx1; i++ )
   172	            {
   173	                int p0 = (borderInterpolate(i-this_.dx1, wholeWidth, this_.rowBorderType) + xofs1)*btab_esz;
   174	                for( j = 0; j < btab_esz; j++ )
   175	                    btab[i*btab_esz + j] = p0 + j;
   176	            }
   177	
   178	            for( i = 0; i < this_.dx2; i++ )
   179	            {
   180	                int p0 = (borderInterpolate(wholeWidth + i, wholeWidth, this_.rowBorderType) + xofs1)*btab_esz;
   181	                for( j = 0; j < btab_esz; j++ )
   182	                    btab[(i + this_.dx1)*btab_esz + j] = p0 + j;
   183	            }
   184	        }
   185	    }
   186	
   187	    this_.rowCount = this_.dstY = 0;
   188	    this_.startY = this_.startY0 = std::max(this_.roi.y - this_.anchor.y, 0);
   189	    this_.endY = std::min(this_.roi.y + this_.roi.height + this_.ksize.height - this_.anchor.y - 1, this_.wholeSize.height);
   190	
   191	    if (this_.columnFilter)
   192	        this_.columnFilter->reset();
   193	    if (this_.filter2D)
   194	        this_.filter2D->reset();
   195	
   196	    return this_.startY;
   197	}
   198	
   199	void inline fillRowData(uchar *row, const uchar *src, int width1, int _dx1, int _dx2,
   200	                int esz, bool makeBorder, const int *btab, int btab_esz)
   201	{
   202	    int i;
   203	    int len = (width1 - _dx2 - _dx1)*esz;
   204	
   205	    memcpy( row + _dx1*esz, src, len );
   206	
   207	    if( makeBorder )
   208	    {
   209	        if( btab_esz*(int)sizeof(int) == esz )
   210	        {
   211	            const int* isrc = (const int*)src;
   212	            int* irow = (int*)row;
   213	            for( i = 0; i < _dx1*btab_esz; i++ )
   214	                irow[i] = isrc[btab[i]];
   215	            for( i = 0; i < _dx2*btab_esz; i++ )
   216	                irow[i + (width1 - _dx2)*btab_esz] = isrc[btab[i+_dx1*btab_esz]];
   217	        }
   218	        else
   219	        {
   220	            for( i = 0; i < _dx1*esz; i++ )
   221	                row[i] = src[btab[i]];
   222	            for( i = 0; i < _dx2*esz; i++ )
   223	                row[i + (width1 - _dx2)*esz] = src[btab[i+_dx1*esz]];
   224	        }
   225	    }
   226	}
   227	
   228	void inline fillBrows(FilterEngine& this_, uchar** brows, int &i, int yOffset, int bufRows, int dy, int kheight )
   229	{
   230	    int max_i = std::min(bufRows, this_.roi.height - (this_.dstY + dy));
   231	    uchar* ringBuf = alignPtr(&this_.ringBuf[0], VEC_ALIGN);
   232	    for( i = 0; i < max_i; i++ )
   233	    {
   234	        int srcY = borderInterpolate(yOffset+i, this_.wholeSize.height, this_.columnBorderType);
   235	        if( srcY < 0 ) // can happen only with constant border type
   236	            brows[i] = alignPtr(&this_.constBorderRow[0], VEC_ALIGN);
   237	        else
   238	        {
   239	            CV_Assert(srcY >= this_.startY);
   240	            if( srcY >= this_.startY + this_.rowCount)
   241	                break;
   242	            int bi = (srcY - this_.startY0) % bufRows;
   243	            brows[i] = ringBuf + bi*this_.bufStep;
   244	        }
   245	    }
   246	}
   247	
   248	void inline incrementRowCount(FilterEngine& this_, int bufRows)
   249	{
   250	    if (++this_.rowCount > bufRows)
   251	    {
   252	        --this_.rowCount;
   253	        ++this_.startY;
   254	    }
   255	}
   256	
   257	int inline getNextBatchCount(FilterEngine& this_, int bufRows, int kheight, int ay, int &count)
   258	{
   259	    int dcount = bufRows - ay - this_.startY - this_.rowCount + this_.roi.y;
   260	    dcount = dcount > 0 ? dcount : bufRows - kheight + 1;
   261	    dcount = std::min(dcount, count);
   262	    count -= dcount;
   263	    return dcount;
   264	}
   265	
   266	// Copy n border pixels starting at border index b0 (0.._dx1-1 left, _dx1.. right) into out.
   267	static inline void copyBorderPixels(uchar* out, const uchar* src, int b0, int n, int esz, bool makeBorder,
   268	                                    const int* btab, int btab_esz, const uchar* constVal)
   269	{
   270	    if( n <= 0 )
   271	        return;
   272	    if( !makeBorder )
   273	    {
   274	        memcpy(out, constVal, n*esz);
   275	        return;
   276	    }
   277	    if( btab_esz*(int)sizeof(int) == esz )
   278	    {
   279	        const int* isrc = (const int*)src;
   280	        int* iout = (int*)out;
   281	        for( int i = 0; i < n*btab_esz; i++ )
   282	            iout[i] = isrc[btab[b0*btab_esz + i]];
   283	    }
   284	    else
   285	    {
   286	        for( int i = 0; i < n*esz; i++ )
   287	            out[i] = src[btab[b0*esz + i]];
   288	    }
   289	}
   290	
   291	// Gather row pixels [0, seg) and [width1 - seg, width1) of a bordered row into out.
   292	static inline void scatterRowEdges(uchar* out, const uchar* src, int seg, int width1, int _dx1, int _dx2,
   293	                                   int esz, bool makeBorder, const int* btab, int btab_esz, const uchar* constVal)
   294	{
   295	    copyBorderPixels(out, src, 0, _dx1, esz, makeBorder, btab, btab_esz, constVal);
   296	    memcpy(out + _dx1*esz, src, (seg - _dx1)*esz);
   297	    out += seg*esz;
   298	    memcpy(out, src + (width1 - seg - _dx1)*esz, (seg - _dx2)*esz);
   299	    copyBorderPixels(out + (seg - _dx2)*esz, src, _dx1, _dx2, esz, makeBorder, btab, btab_esz, constVal);
   300	}
   301	
   302	// Separable box filter whose inner region is computed by this_.rowColumnFilter in one pass.
   303	// Only the pixels the fused kernel does not produce go through rowFilter/columnFilter:
   304	// the top/bottom kx rows at image borders and the left/right kx columns of the other rows.
   305	static int proceedRowColumnSeparable(FilterEngine& this_, const uchar* src, int srcstep, uchar* dst, int dststep)
   306	{
   307	    const int esz = (int)getElemSize(this_.srcType);
   308	    const int bsz = (int)getElemSize(this_.bufType);
   309	    const int bsz2 = bsz*2;
   310	    const int dsz = (int)getElemSize(this_.dstType);
   311	    const int cn = CV_MAT_CN(this_.bufType);
   312	    const int k = this_.ksize.width, kx = k / 2;
   313	    const int width = this_.roi.width, height = this_.roi.height;
   314	    const int width1 = width + k - 1;
   315	    const int wholeHeight = this_.wholeSize.height;
   316	    const int _dx1 = this_.dx1, _dx2 = this_.dx2;
   317	    const bool makeBorder = (_dx1 > 0 || _dx2 > 0) && this_.rowBorderType != BORDER_CONSTANT;
   318	    const int* btab = &this_.borderTab[0];
   319	    const int btab_esz = this_.borderElemSize;
   320	    const uchar* constVal = this_.constBorderValue.empty() ? 0 : &this_.constBorderValue[0];
   321	    const int xofs1 = std::min(this_.roi.x, this_.anchor.x);
   322	    const int y0 = this_.roi.y;
   323	    BaseRowFilter& rowFilter = *this_.rowFilter;
   324	    BaseColumnFilter& columnFilter = *this_.columnFilter;
   325	
   326	    const int top = this_.roi.y >= kx ? 0 : kx;
   327	    const int bottom = this_.roi.y + height + kx <= wholeHeight ? 0 : kx;
   328	    const int inner = height - top - bottom;
   329	
   330	    auto srcRowPtr = [&](int y) { return src + (ptrdiff_t)(y - y0)*srcstep - xofs1*esz; };
   331	
   332	    // Rows at the top/bottom image border: full row sums, then one column pass.
   333	    uchar* srcRow = &this_.srcRow[0];
   334	    uchar* ringBuf = alignPtr(&this_.ringBuf[0], VEC_ALIGN);
   335	    const uchar* constRow = this_.columnBorderType == BORDER_CONSTANT ? alignPtr(&this_.constBorderRow[0], VEC_ALIGN) : 0;
   336	    const uchar* brows[16];
   337	    for( int part = 0; part < 2; part++ )
   338	    {
   339	        int nOut = part == 0 ? top : bottom;
   340	        if( nOut == 0 )
   341	            continue;
   342	        int dy0 = part == 0 ? 0 : height - bottom;
   343	        int nIn = nOut + k - 1;
   344	        CV_Assert( nIn <= (int)this_.rows.size() );
   345	        for( int i = 0; i < nIn; i++ )
   346	        {
   347	            int y = borderInterpolate(this_.roi.y + dy0 - kx + i, wholeHeight, this_.columnBorderType);
   348	            if( y < 0 )
   349	            {
   350	                brows[i] = constRow;
   351	                continue;
   352	            }
   353	            uchar* brow = ringBuf + i*this_.bufStep;
   354	            fillRowData(srcRow, srcRowPtr(y), width1, _dx1, _dx2, esz, makeBorder, btab, btab_esz);
   355	            rowFilter(srcRow, brow, width, cn);
   356	            brows[i] = brow;
   357	        }
   358	        columnFilter.reset();
   359	        columnFilter(brows, dst + (ptrdiff_t)dy0*dststep, dststep, nOut, width*cn);
   360	    }
   361	
   362	    if( inner > 0 )
   363	    {
   364	        // Left/right kx columns of the inner rows, in chunks of up to 128 output rows.
   365	        // Each source row contributes two segments of seg pixels (row pixels [0, seg) and
   366	        // [width1 - seg, width1)); a chunk's segments are row-summed in one call, then each
   367	        // side gets one column pass.
   368	        const int seg = k + kx - 1;
   369	        for( int y = 0; y < inner; y += 64 )
   370	        {
   371	            const int nOut = std::min(64, inner - y);
   372	            const int nIn = nOut + k - 1;
   373	            AutoBuffer<uchar> _edge((size_t)nIn*2*seg*(esz + bsz) + VEC_ALIGN);
   374	            uchar* edge = _edge.data();
   375	            uchar* buf3 = alignPtr(edge + (size_t)nIn*2*seg*esz, VEC_ALIGN);
   376	            for( int i = 0; i < nIn; i++ )
   377	                scatterRowEdges(edge + (size_t)i*2*seg*esz, srcRowPtr(this_.roi.y + top + y - kx + i), seg, width1,
   378	                                _dx1, _dx2, esz, makeBorder, btab, btab_esz, constVal);
   379	            rowFilter(edge, buf3, nIn*2*seg - (k - 1), cn);
   380	
   381	            uchar* dstChunk = dst + (ptrdiff_t)(top + y)*dststep;
   382	            for( int side = 0; side < 2; side++ )
   383	            {
   384	                std::vector<const uchar*> erows(nIn);
   385	                for( int i = 0; i < nIn; i++ )
   386	                    erows[i] = buf3 + ((size_t)i*2 + side)*seg*bsz;
   387	                columnFilter(&erows[0], dstChunk + (side ? (width - kx)*dsz : 0), dststep, nOut, kx*cn);
   388	            }
   389	        }
   390	
   391	        // The fused filter walks each column strip down all its rows. On wide rows that thrashes
   392	        // the caches and hardware prefetchers, so it runs on bands of rows of about 256 KB.
   393	        // Bands are independent. Images with at least 1 MB of work per thread are split into
   394	        // one stripe per thread; smaller ones lose more to thread wake-up than they gain.
   395	        const size_t rowBytes = (size_t)width*(esz + dsz);
   396	        const int nstripes = (int)std::max((size_t)1, std::min((size_t)std::max(1, getNumThreads()), rowBytes*inner >> 20));
   397	        int band = std::max(8, (int)std::min((size_t)inner, ((size_t)256 << 10) / rowBytes));
   398	        if( nstripes > 1 )
   399	            band = std::max(8, std::min(band, (inner + nstripes - 1) / nstripes));
   400	        // printf("band=%d nstripes=%d\n", band, nstripes);
   401	        const int nBands = (inner + band - 1) / band;
   402	        BaseRowColumnFilter& rowColumnFilter = *this_.rowColumnFilter;
   403	        const int roiY = this_.roi.y;
   404	        parallel_for_(Range(0, nBands), [&](const Range& r)
   405	        {
   406	            for( int b = r.start; b < r.end; b++ )
   407	            {
   408	                const int yd = top + b*band;
   409	                const uchar* srcBand = src + (ptrdiff_t)(roiY + yd - kx - y0)*srcstep;
   410	                rowColumnFilter(srcBand, dst + (ptrdiff_t)yd*dststep, srcstep, dststep, width,
   411	                                std::min(band, inner - b*band), cn);
   412	            }
   413	        }, nstripes);
   414	    }
   415	    return height;
   416	}
   417	
   418	int FilterEngine__proceed(FilterEngine& this_, const uchar* src, int srcstep, int count,
   419	                          uchar* dst, int dststep)
   420	{
   421	    CV_INSTRUMENT_REGION();
   422	
   423	    CV_DbgAssert(this_.wholeSize.width > 0 && this_.wholeSize.height > 0 );
   424	
   425	    const int *btab = &this_.borderTab[0];
   426	    int esz = (int)getElemSize(this_.srcType), btab_esz = this_.borderElemSize;
   427	    uchar** brows = &this_.rows[0];
   428	    int bufRows = (int)this_.rows.size();
   429	    int cn = CV_MAT_CN(this_.bufType);
   430	    int width = this_.roi.width, kwidth = this_.ksize.width;
   431	    int kheight = this_.ksize.height, ay = this_.anchor.y;
   432	    int _dx1 = this_.dx1, _dx2 = this_.dx2;
   433	    int width1 = this_.roi.width + kwidth - 1;
   434	    int xofs1 = std::min(this_.roi.x, this_.anchor.x);
   435	    bool isSep = this_.isSeparable();
   436	    bool makeBorder = (_dx1 > 0 || _dx2 > 0) && this_.rowBorderType != BORDER_CONSTANT;
   437	    int dy = 0, i = 0;
   438	    int startY0 = this_.startY0;
   439	    int bufStep = this_.bufStep;
   440	
   441	    src -= xofs1*esz;
   442	    count = std::min(count, this_.remainingInputRows());
   443	
   444	    CV_Assert(src && dst && count > 0);
   445	    bool isRowColumnSeparable = this_.isRowColumnSeparable();
   446	
   447	    // The fused path writes dst before it has finished reading src, so any overlap
   448	    // (in-place calls on an ROI included) must take the row-buffered path.
   449	    const uchar* srcEnd = src + (ptrdiff_t)srcstep*(count - 1) + (ptrdiff_t)(width1 - _dx1 - _dx2)*esz;
   450	    const uchar* dstEnd = dst + (ptrdiff_t)dststep*(this_.roi.height - 1) + (ptrdiff_t)width*getElemSize(this_.dstType);
   451	    bool overlap = src < dstEnd && dst < srcEnd;
   452	
   453	    // The fused path needs the whole ROI in one call and a centered square kernel.
   454	    if(width <= 32 || this_.roi.height <= 2 || overlap || isRowColumnSeparable && width*cn < this_.rowColumnFilter->minWidth || this_.dstY != 0 || this_.rowCount != 0 || count != this_.endY - this_.startY || kheight != kwidth || this_.anchor.x != kwidth/2 || this_.roi.height <= kheight)
   455	        isRowColumnSeparable = false;
   456	
   457	    if(isSep && isRowColumnSeparable)
   458	    {
   459	        dy = proceedRowColumnSeparable(this_, src + xofs1*esz, srcstep, dst, dststep);
   460	        this_.dstY += dy;
   461	        CV_Assert(this_.dstY <= this_.roi.height);
   462	        return dy;
   463	    }
   464	
   465	    uchar* ringBuf = alignPtr(&this_.ringBuf[0], VEC_ALIGN);
   466	    uchar* srcRow = &this_.srcRow[0];
   467	
   468	    // Separable: row-filter each source row into the ring buffer, column-filter at the end.
   469	    // Non-separable (filter2D): copy the bordered row into the ring buffer, filter2D at the end.
   470	    for(;; dst += dststep*i, dy += i)
   471	    {
   472	        int dcount = getNextBatchCount(this_, bufRows, kheight, ay, count);
   473	
   474	        for( ; dcount-- > 0; src += srcstep )
   475	        {
   476	            int bi = (this_.startY - startY0 + this_.rowCount) % bufRows;
   477	            uchar* brow = ringBuf + bi*bufStep;
   478	            incrementRowCount(this_, bufRows);
   479	            fillRowData(isSep ? srcRow : brow, src, width1, _dx1, _dx2, esz, makeBorder, btab, btab_esz);
   480	            if( isSep )
   481	                (*this_.rowFilter)(srcRow, brow, width, CV_MAT_CN(this_.srcType));
   482	        }
   483	        fillBrows(this_, brows, i, (this_.dstY + dy + this_.roi.y - ay),  bufRows, dy, kheight);
   484	        if( i < kheight )
   485	            break;
   486	        i -= kheight - 1;
   487	        if( isSep )
   488	            (*this_.columnFilter)((const uchar**)brows, dst, dststep, i, this_.roi.width*cn);
   489	        else
   490	            (*this_.filter2D)((const uchar**)brows, dst, dststep, i, this_.roi.width, cn);
   491	    }
   492	
   493	    this_.dstY += dy;
   494	    CV_Assert(this_.dstY <= this_.roi.height);
   495	    return dy;
   496	}
   497	
   498	// Lightweight tile border fill, templated on element size (bytes) so the
   499	// compiler can inline and optimize memcpy for common fixed sizes (1, 2, 4 …).
   500	// Avoids the full cv::copyMakeBorder() overhead: no OpenCL/IPP dispatch,
   501	// no Mat header re-allocation, and a single AutoBuffer for the border table.
   502	template<int esz>
   503	static void fillTileBorder(
   504	    const uchar* src, size_t srcstep, int src_w, int src_h,
   505	    uchar*       dst, size_t dststep,
   506	    int pad_top, int pad_bottom, int pad_left, int pad_right,
   507	    int borderType, const uchar* constVal)
   508	{
   509	    const int dst_w = src_w + pad_left + pad_right;
   510	
   511	    // ── Left/right column offset table (byte offsets into a source row) ────────
   512	    AutoBuffer<int> _tab(pad_left + pad_right);
   513	    int* tab = _tab.data();
   514	    for (int i = 0; i < pad_left; i++)
   515	        tab[i] = borderInterpolate(i - pad_left, src_w, borderType) * esz;
   516	    for (int i = 0; i < pad_right; i++)
   517	        tab[pad_left + i] = borderInterpolate(src_w + i, src_w, borderType) * esz;
   518	
   519	    // For BORDER_CONSTANT top/bottom rows, pre-build a full-width fill row.
   520	    AutoBuffer<uchar> _constRow;
   521	    uchar* constRow = nullptr;
   522	    if (borderType == BORDER_CONSTANT && (pad_top > 0 || pad_bottom > 0))
   523	    {
   524	        _constRow.allocate(dst_w * esz);
   525	        constRow = _constRow.data();
   526	        for (int x = 0; x < dst_w; x++)
   527	            memcpy(constRow + x * esz, constVal, esz);
   528	    }
   529	
   530	    // ── Interior rows ─────────────────────────────────────────────────────────
   531	    uchar* dstRow = dst + pad_top * dststep;
   532	    for (int r = 0; r < src_h; r++, dstRow += dststep, src += srcstep)
   533	    {
   534	        // Copy source pixels into the interior portion of the row.
   535	        memcpy(dstRow + pad_left * esz, src, src_w * esz);
   536	
   537	        if (borderType == BORDER_CONSTANT)
   538	        {
   539	            for (int i = 0; i < pad_left; i++)
   540	                memcpy(dstRow + i * esz, constVal, esz);
   541	            for (int i = 0; i < pad_right; i++)
   542	                memcpy(dstRow + (pad_left + src_w + i) * esz, constVal, esz);
   543	        }
   544	        else
   545	        {
   546	            for (int i = 0; i < pad_left; i++)
   547	                memcpy(dstRow + i * esz, src + tab[i], esz);
   548	            for (int i = 0; i < pad_right; i++)
   549	                memcpy(dstRow + (pad_left + src_w + i) * esz, src + tab[pad_left + i], esz);
   550	        }
   551	    }
   552	
   553	    // ── Top rows ──────────────────────────────────────────────────────────────
   554	    for (int r = 0; r < pad_top; r++)
   555	    {
   556	        if (borderType == BORDER_CONSTANT)
   557	            memcpy(dst + r * dststep, constRow, dst_w * esz);
   558	        else
   559	        {
   560	            int j = borderInterpolate(r - pad_top, src_h, borderType);
   561	            memcpy(dst + r * dststep, dst + (pad_top + j) * dststep, dst_w * esz);
   562	        }
   563	    }
   564	
   565	    // ── Bottom rows ───────────────────────────────────────────────────────────
   566	    uchar* dstBot = dst + (pad_top + src_h) * dststep;
   567	    for (int r = 0; r < pad_bottom; r++)
   568	    {
   569	        if (borderType == BORDER_CONSTANT)
   570	            memcpy(dstBot + r * dststep, constRow, dst_w * esz);
   571	        else
   572	        {
   573	            int j = borderInterpolate(src_h + r, src_h, borderType);
   574	            memcpy(dstBot + r * dststep, dst + (pad_top + j) * dststep, dst_w * esz);
   575	        }
   576	    }
   577	}
   578	
   579	class TiledFilterInvoker : public ParallelLoopBody
   580	{
   581	    struct TiledFilterBuffers {
   582	        Mat padded_tile;
   583	        Mat hbuf;
   584	    };
   585	
   586	public:
   587	    TiledFilterInvoker(FilterEngine& _fe, const Mat& _src, Mat& _dst, int _tileSize = 128)
   588	        : fe(_fe), src(_src), dst(_dst), tileSize(_tileSize)
   589	    {
   590	        tilesX = (dst.cols + tileSize - 1) / tileSize;
   591	    }
   592	
   593	    virtual void operator() (const Range& range) const CV_OVERRIDE
   594	    {
   595	        int ax = fe.anchor.x, kwidth = fe.ksize.width;
   596	        int ay = fe.anchor.y, kheight = fe.ksize.height;
   597	        int dx1 = ax, dx2 = kwidth - ax - 1;
   598	        int dy1 = ay, dy2 = kheight - ay - 1;
   599	
   600	        int borderType = fe.rowBorderType;
   601	        int cn = CV_MAT_CN(fe.srcType);
   602	        bool isSep = fe.isSeparable();
   603	
   604	        TiledFilterBuffers& tls = tlsData.getRef();
   605	
   606	        for (int i = range.start; i < range.end; i++)
   607	        {
   608	            int ty = i / tilesX;
   609	            int tx = i % tilesX;
   610	
   611	            int dst_x = tx * tileSize;
   612	            int dst_y = ty * tileSize;
   613	            int w = std::min(tileSize, dst.cols - dst_x);
   614	            int h = std::min(tileSize, dst.rows - dst_y);
   615	
   616	            Size wholeSize;
   617	            Point ofs;
   618	            src.locateROI(wholeSize, ofs);
   619	
   620	            // Parent coordinates.
   621	            int src_x1 = ofs.x + dst_x - dx1, src_y1 = ofs.y + dst_y - dy1;
   622	            int src_x2 = ofs.x + dst_x + w + dx2,
   623	                src_y2 = ofs.y + dst_y + h + dy2;
   624	
   625	            int pad_top    = std::max(0, -src_y1);
   626	            int pad_bottom = std::max(0, src_y2 - wholeSize.height);
   627	            int pad_left   = std::max(0, -src_x1);
   628	            int pad_right = std::max(0, src_x2 - wholeSize.width);
   629	
   630	            Mat src_region = src(Rect(dst_x, dst_y, w, h)).adjustROI(dy1, dy2, dx1, dx2);
   631	
   632	            Mat tile_mat;
   633	            if (pad_top == 0 && pad_bottom == 0 && pad_left == 0 && pad_right == 0)
   634	            {
   635	                tile_mat = src_region;
   636	            }
   637	            else
   638	            {
   639	                int padded_w = w + dx1 + dx2;
   640	                int padded_h = h + dy1 + dy2;
   641	                if (tls.padded_tile.cols < padded_w || tls.padded_tile.rows < padded_h || tls.padded_tile.type() != fe.srcType)
   642	                    tls.padded_tile.create(padded_h, padded_w, fe.srcType);
   643	
   644	                tile_mat = tls.padded_tile(Rect(0, 0, padded_w, padded_h));
   645	
   646	                const int esz = (int)CV_ELEM_SIZE(fe.srcType);
   647	                const uchar* cval = fe.constBorderValue.empty() ? nullptr : &fe.constBorderValue[0];
   648	
   649	#define FILL_BORDER(E) fillTileBorder<E>(src_region.ptr(), (size_t)src_region.step, \
   650	    src_region.cols, src_region.rows, tile_mat.ptr(), (size_t)tile_mat.step, \
   651	    pad_top, pad_bottom, pad_left, pad_right, borderType, cval)
   652	                switch (esz)
   653	                {
   654	                case 1:  FILL_BORDER(1);  break;
   655	                case 2:  FILL_BORDER(2);  break;
   656	                case 3:  FILL_BORDER(3);  break;
   657	                case 4:  FILL_BORDER(4);  break;
   658	                case 6:  FILL_BORDER(6);  break;
   659	                case 8:  FILL_BORDER(8);  break;
   660	                case 12: FILL_BORDER(12); break;
   661	                case 16: FILL_BORDER(16); break;
   662	                default:
   663	                {
   664	                    // Generic fallback for exotic element sizes.
   665	                    Scalar bv = Scalar::all(0);
   666	                    if (!fe.constBorderValue.empty())
   667	                    {
   668	                        const uchar* bptr = &fe.constBorderValue[0];
   669	                        int depth = CV_MAT_DEPTH(fe.srcType);
   670	                        for (int k = 0; k < cn; k++)
   671	                        {
   672	                            switch(depth)
   673	                            {
   674	                            case CV_8U:  bv[k] = bptr[k]; break;
   675	                            case CV_8S:  bv[k] = ((const schar*)bptr)[k]; break;
   676	                            case CV_16U: bv[k] = ((const ushort*)bptr)[k]; break;
   677	                            case CV_16S: bv[k] = ((const short*)bptr)[k]; break;
   678	                            case CV_32S: bv[k] = ((const int*)bptr)[k]; break;
   679	                            case CV_32F: bv[k] = ((const float*)bptr)[k]; break;
   680	                            case CV_64F: bv[k] = ((const double*)bptr)[k]; break;
   681	                            default: bv[k] = bptr[k];
   682	                            }
   683	                        }
   684	                    }
   685	                    copyMakeBorder(src_region, tile_mat, pad_top, pad_bottom, pad_left, pad_right, borderType, bv);
   686	                }
   687	                }
   688	#undef FILL_BORDER
   689	            }
   690	
   691	            uchar* dst_ptr = dst.ptr(dst_y) + dst_x * dst.elemSize();
   692	            if (isSep)
   693	            {
   694	                int hstep = (int)alignSize(w * CV_ELEM_SIZE(fe.bufType), VEC_ALIGN);
   695	                if (tls.hbuf.rows < tile_mat.rows || tls.hbuf.cols < hstep)
   696	                    tls.hbuf.create(tile_mat.rows, hstep, CV_8U);
   697	
   698	                uchar* hbuf = tls.hbuf.ptr();
   699	                for (int r = 0; r < tile_mat.rows; r++)
   700	                    (*fe.rowFilter)(tile_mat.ptr(r), hbuf + r * hstep, w, cn);
   701	
   702	                AutoBuffer<const uchar*> _brows(h + kheight - 1);
   703	                const uchar** brows = _brows.data();
   704	                for (int m = 0; m < h + kheight - 1; m++)
   705	                    brows[m] = hbuf + m * hstep;
   706	
   707	                (*fe.columnFilter)(brows, dst_ptr, (int)dst.step, h, w * cn);
   708	            }
   709	            else
   710	            {
   711	                AutoBuffer<const uchar*> _brows(h + kheight - 1);
   712	                const uchar** brows = _brows.data();
   713	                for (int k = 0; k < h + kheight - 1; k++)
   714	                    brows[k] = tile_mat.ptr(k);
   715	
   716	                (*fe.filter2D)(brows, dst_ptr, (int)dst.step, h, w, cn);
   717	            }
   718	        }
   719	    }
   720	
   721	private:
   722	    FilterEngine& fe;
   723	    const Mat& src;
   724	    Mat& dst;
   725	    int tileSize;
   726	    int tilesX;
   727	    mutable TLSData<TiledFilterBuffers> tlsData;
   728	};
   729	
   730	void FilterEngine__apply(FilterEngine& this_, const Mat& src, Mat& dst, const Size& wsz, const Point& ofs)
   731	{
   732	    CV_INSTRUMENT_REGION();
   733	
   734	    CV_DbgAssert(src.type() == this_.srcType && dst.type() == this_.dstType);
   735	
   736	    // Tiled Fast Path for stateless parallel filters on large images.
   737	    int nthreads = cv::getNumThreads();
   738	    if (this_.isStateless() && nthreads > 1 &&
   739	        (size_t)src.total() >= std::max((size_t)1024 * 1024, (size_t)nthreads * 64 * 1024) &&
   740	        this_.rowBorderType == this_.columnBorderType)
   741	    {
   742	        // Robust cloning for in-place/overlapping operations with ROI support.
   743	        Size resolved_wsz = wsz;
   744	        Point resolved_ofs = ofs;
   745	        if (resolved_wsz.width < 0) {
   746	            src.locateROI(resolved_wsz, resolved_ofs);
   747	        }
   748	
   749	        bool overlap = (src.data <= dst.dataend && dst.data <= src.dataend);
   750	        Mat src_copy;
   751	        if (resolved_wsz == src.size()) {
   752	            src_copy = overlap ? src.clone() : src;
   753	        } else {
   754	            // In case of ROI.
   755	            Mat parent(resolved_wsz, src.type(),
   756	                       (void*)(src.data - resolved_ofs.y * src.step -
   757	                               resolved_ofs.x * src.elemSize()),
   758	                       src.step);
   759	            if (overlap) {
   760	                // Clone the ROI only: the tiles read nothing else.
   761	                src_copy = parent(Rect(resolved_ofs, src.size())).clone();
   762	            } else {
   763	                // Actually src_copy = src but makes sure src_copy is seen as a sub-matrix
   764	                // because sepFilter2D creates a submatrix on the fly without having it be
   765	                // an official sub-matrix (which would make locateROI fail in TiledFilterInvoker)
   766	                src_copy = parent(Rect(resolved_ofs, src.size()));
   767	            }
   768	        }
   769	
   770	        // Heuristic: Balance L2 cache locality (128) vs parallel load balancing (64).
   771	        int tileSize = (src.total() < (size_t)nthreads * 128 * 128 * 4) ? 64 : 128;
   772	        int totalTiles = ((dst.cols + tileSize - 1) / tileSize) * ((dst.rows + tileSize - 1) / tileSize);
   773	
   774	        // Tiles must reach a thread in contiguous runs, not scattered across the image.
   775	        TiledFilterInvoker invoker(this_, src_copy, dst, tileSize);
   776	        parallel_for_(Range(0, totalTiles), invoker, nthreads);
   777	        return;
   778	    }
   779	
   780	    FilterEngine__start(this_, wsz, src.size(), ofs);
   781	    int y = this_.startY - ofs.y;
   782	    FilterEngine__proceed(this_,
   783	            src.ptr() + y * (ptrdiff_t)src.step,
   784	            (int)src.step,
   785	            this_.endY - this_.startY,
   786	            dst.ptr(),
   787	            (int)dst.step );
   788	}
   789	
   790	struct RowNoVec
   791	{
   792	    RowNoVec() {}
   793	    RowNoVec(const Mat&) {}
   794	    int operator()(const uchar*, uchar*, int, int) const { return 0; }
   795	};
   796	
   797	struct ColumnNoVec
   798	{
   799	    ColumnNoVec() {}
   800	    ColumnNoVec(const Mat&, int, int, double) {}
   801	    int operator()(const uchar**, uchar*, int) const { return 0; }
   802	};
   803	
   804	struct SymmRowSmallNoVec
   805	{
   806	    SymmRowSmallNoVec() {}
   807	    SymmRowSmallNoVec(const Mat&, int) {}
   808	    int operator()(const uchar*, uchar*, int, int) const { return 0; }
   809	};
   810	
   811	struct SymmColumnSmallNoVec
   812	{
   813	    SymmColumnSmallNoVec() {}
   814	    SymmColumnSmallNoVec(const Mat&, int, int, double) {}
   815	    int operator()(const uchar**, uchar*, int) const { return 0; }
   816	};
   817	
   818	struct FilterNoVec
   819	{
   820	    FilterNoVec() {}
   821	    FilterNoVec(const Mat&, int, double) {}
   822	    int operator()(const uchar**, uchar*, int) const { return 0; }
   823	};
   824	
   825	
   826	#if (CV_SIMD || CV_SIMD_SCALABLE)
   827	
   828	///////////////////////////////////// 8u-16s & 8u-8u //////////////////////////////////
   829	
   830	struct RowVec_8u32s
   831	{
   832	    RowVec_8u32s() { smallValues = false; }
   833	    RowVec_8u32s( const Mat& _kernel )
   834	    {
   835	        kernel = _kernel;
   836	        smallValues = true;
   837	        int k, ksize = kernel.rows + kernel.cols - 1;
   838	        for( k = 0; k < ksize; k++ )
   839	        {
   840	            int v = kernel.ptr<int>()[k];
   841	            if( v < SHRT_MIN || v > SHRT_MAX )
   842	            {
   843	                smallValues = false;
   844	                break;
   845	            }
   846	        }
   847	    }
   848	
   849	    int operator()(const uchar* _src, uchar* _dst, int width, int cn) const
   850	    {
   851	        CV_INSTRUMENT_REGION();
   852	
   853	        int i = 0, k, _ksize = kernel.rows + kernel.cols - 1;
   854	        int* dst = (int*)_dst;
   855	        const int* _kx = kernel.ptr<int>();
   856	        width *= cn;
   857	
   858	        if( smallValues )
   859	        {
   860	            for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes() )
   861	            {
   862	                const uchar* src = _src + i;
   863	                v_int32 s0 = vx_setzero_s32();
   864	                v_int32 s1 = vx_setzero_s32();
   865	                v_int32 s2 = vx_setzero_s32();
   866	                v_int32 s3 = vx_setzero_s32();
   867	                k = 0;
   868	                for (; k <= _ksize - 2; k += 2, src += 2 * cn)
   869	                {
   870	                    v_int32 f = vx_setall_s32((_kx[k] & 0xFFFF) | (_kx[k + 1] << 16));
   871	                    v_uint8 x0, x1;
   872	                    v_zip(vx_load(src), vx_load(src + cn), x0, x1);
   873	                    s0 = v_add(s0, v_dotprod(v_reinterpret_as_s16(v_expand_low(x0)), v_reinterpret_as_s16(f)));
   874	                    s1 = v_add(s1, v_dotprod(v_reinterpret_as_s16(v_expand_high(x0)), v_reinterpret_as_s16(f)));
   875	                    s2 = v_add(s2, v_dotprod(v_reinterpret_as_s16(v_expand_low(x1)), v_reinterpret_as_s16(f)));
   876	                    s3 = v_add(s3, v_dotprod(v_reinterpret_as_s16(v_expand_high(x1)), v_reinterpret_as_s16(f)));
   877	                }
   878	                if (k < _ksize)
   879	                {
   880	                    v_int32 f = vx_setall_s32(_kx[k]);
   881	                    v_uint16 x0, x1;
   882	                    v_expand(vx_load(src), x0, x1);
   883	                    s0 = v_add(s0, v_dotprod(v_reinterpret_as_s16(v_expand_low(x0)), v_reinterpret_as_s16(f)));
   884	                    s1 = v_add(s1, v_dotprod(v_reinterpret_as_s16(v_expand_high(x0)), v_reinterpret_as_s16(f)));
   885	                    s2 = v_add(s2, v_dotprod(v_reinterpret_as_s16(v_expand_low(x1)), v_reinterpret_as_s16(f)));
   886	                    s3 = v_add(s3, v_dotprod(v_reinterpret_as_s16(v_expand_high(x1)), v_reinterpret_as_s16(f)));
   887	                }
   888	                v_store(dst + i, s0);
   889	                v_store(dst + i + VTraits<v_int32>::vlanes(), s1);
   890	                v_store(dst + i + 2*VTraits<v_int32>::vlanes(), s2);
   891	                v_store(dst + i + 3*VTraits<v_int32>::vlanes(), s3);
   892	            }
   893	            if( i <= width - VTraits<v_uint16>::vlanes() )
   894	            {
   895	                const uchar* src = _src + i;
   896	                v_int32 s0 = vx_setzero_s32();
   897	                v_int32 s1 = vx_setzero_s32();
   898	                k = 0;
   899	                for( ; k <= _ksize - 2; k += 2, src += 2*cn )
   900	                {
   901	                    v_int32 f = vx_setall_s32((_kx[k] & 0xFFFF) | (_kx[k + 1] << 16));
   902	                    v_uint16 x0, x1;
   903	                    v_zip(vx_load_expand(src), vx_load_expand(src + cn), x0, x1);
   904	                    s0 = v_add(s0, v_dotprod(v_reinterpret_as_s16(x0), v_reinterpret_as_s16(f)));
   905	                    s1 = v_add(s1, v_dotprod(v_reinterpret_as_s16(x1), v_reinterpret_as_s16(f)));
   906	                }
   907	                if( k < _ksize )
   908	                {
   909	                    v_int32 f = vx_setall_s32(_kx[k]);
   910	                    v_uint32 x0, x1;
   911	                    v_expand(vx_load_expand(src), x0, x1);
   912	                    s0 = v_add(s0, v_dotprod(v_reinterpret_as_s16(x0), v_reinterpret_as_s16(f)));
   913	                    s1 = v_add(s1, v_dotprod(v_reinterpret_as_s16(x1), v_reinterpret_as_s16(f)));
   914	                }
   915	                v_store(dst + i, s0);
   916	                v_store(dst + i + VTraits<v_int32>::vlanes(), s1);
   917	                i += VTraits<v_uint16>::vlanes();
   918	            }
   919	            if( i <= width - VTraits<v_uint32>::vlanes() )
   920	            {
   921	                v_int32 d = vx_setzero_s32();
   922	                k = 0;
   923	                const uchar* src = _src + i;
   924	                for (; k <= _ksize - 2; k += 2, src += 2*cn)
   925	                {
   926	                    v_int32 f = vx_setall_s32((_kx[k] & 0xFFFF) | (_kx[k + 1] << 16));
   927	                    v_uint32 x0, x1;
   928	                    v_zip(vx_load_expand_q(src), vx_load_expand_q(src + cn), x0, x1);
   929	                    d = v_add(d, v_dotprod(v_pack(v_reinterpret_as_s32(x0), v_reinterpret_as_s32(x1)), v_reinterpret_as_s16(f)));
   930	                }
   931	                if (k < _ksize)
   932	                    d = v_add(d, v_dotprod(v_reinterpret_as_s16(vx_load_expand_q(src)), v_reinterpret_as_s16(vx_setall_s32(_kx[k]))));
   933	                v_store(dst + i, d);
   934	                i += VTraits<v_uint32>::vlanes();
   935	            }
   936	        }
   937	        return i;
   938	    }
   939	
   940	    Mat kernel;
   941	    bool smallValues;
   942	};
   943	
   944	struct RowVec_8u32f
   945	{
   946	    RowVec_8u32f() {}
   947	    RowVec_8u32f( const Mat& _kernel ) : kernel(_kernel) {}
   948	
   949	    int operator()(const uchar* _src, uchar* _dst, int width, int cn) const
   950	    {
   951	        CV_INSTRUMENT_REGION();
   952	
   953	        int i = 0, k, _ksize = kernel.rows + kernel.cols - 1;
   954	        float* dst = (float*)_dst;
   955	        const float* _kx = kernel.ptr<float>();
   956	        width *= cn;
   957	        for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes() )
   958	        {
   959	            v_float32 s0 = vx_setzero_f32();
   960	            v_float32 s1 = vx_setzero_f32();
   961	            v_float32 s2 = vx_setzero_f32();
   962	            v_float32 s3 = vx_setzero_f32();
   963	            k = 0;
   964	            for( ; k < _ksize ; k++ )
   965	            {
   966	                v_float32 f = vx_setall_f32(_kx[k]);
   967	                const uchar* src = (const uchar*)_src + i + k * cn;
   968	                v_float32 vs_ll = v_cvt_f32(v_reinterpret_as_s32(vx_load_expand_q(src)));
   969	                v_float32 vs_lh = v_cvt_f32(v_reinterpret_as_s32(vx_load_expand_q(src + VTraits<v_float32>::vlanes())));
   970	                v_float32 vs_hl = v_cvt_f32(v_reinterpret_as_s32(vx_load_expand_q(src + 2*VTraits<v_float32>::vlanes())));
   971	                v_float32 vs_hh = v_cvt_f32(v_reinterpret_as_s32(vx_load_expand_q(src + 3*VTraits<v_float32>::vlanes())));
   972	                s0 = v_muladd(vs_ll, f, s0);
   973	                s1 = v_muladd(vs_lh, f, s1);
   974	                s2 = v_muladd(vs_hl, f, s2);
   975	                s3 = v_muladd(vs_hh, f, s3);
   976	            }
   977	            v_store(dst + i, s0);
   978	            v_store(dst + i + VTraits<v_float32>::vlanes(), s1);
   979	            v_store(dst + i + 2*VTraits<v_float32>::vlanes(), s2);
   980	            v_store(dst + i + 3*VTraits<v_float32>::vlanes(), s3);
   981	        }
   982	        return i;
   983	    }
   984	
   985	    Mat kernel;
   986	};
   987	
   988	struct SymmRowSmallVec_8u32s
   989	{
   990	    SymmRowSmallVec_8u32s() { smallValues = false; int16Sums = false; symmetryType = 0; }
   991	    SymmRowSmallVec_8u32s( const Mat& _kernel, int _symmetryType )
   992	    {
   993	        kernel = _kernel;
   994	        symmetryType = _symmetryType;
   995	        smallValues = true;
   996	        int k, ksize = kernel.rows + kernel.cols - 1;
   997	        int absSum = 0;
   998	        for( k = 0; k < ksize; k++ )
   999	        {
  1000	            int v = kernel.ptr<int>()[k];
  1001	            if( v < SHRT_MIN || v > SHRT_MAX )
  1002	            {
  1003	                smallValues = false;
  1004	                break;
  1005	            }
  1006	            absSum += std::abs(v);
  1007	        }
  1008	        int16Sums = smallValues && absSum*UCHAR_MAX <= SHRT_MAX;
  1009	    }
  1010	
  1011	    int operator()(const uchar* src, uchar* _dst, int width, int cn) const
  1012	    {
  1013	        CV_INSTRUMENT_REGION();
  1014	
  1015	        int i = 0, j, k, _ksize = kernel.rows + kernel.cols - 1;
  1016	        int* dst = (int*)_dst;
  1017	        bool symmetrical = (symmetryType & KERNEL_SYMMETRICAL) != 0;
  1018	        const int* kx = kernel.ptr<int>() + _ksize/2;
  1019	        if( !smallValues )
  1020	            return 0;
  1021	
  1022	        src += (_ksize/2)*cn;
  1023	        width *= cn;
  1024	
  1025	        if( symmetrical )
  1026	        {
  1027	            if( _ksize == 1 )
  1028	                return 0;
  1029	            if( _ksize == 3 )
  1030	            {
  1031	                if( kx[0] == 2 && kx[1] == 1 )
  1032	                {
  1033	                    for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes(), src += VTraits<v_uint8>::vlanes() )
  1034	                    {
  1035	                        v_uint16 x0l, x0h, x1l, x1h, x2l, x2h;
  1036	                        v_expand(vx_load(src - cn), x0l, x0h);
  1037	                        v_expand(vx_load(src), x1l, x1h);
  1038	                        v_expand(vx_load(src + cn), x2l, x2h);
  1039	                        x1l = v_add_wrap(v_add_wrap(x1l, x1l), v_add_wrap(x0l, x2l));
  1040	                        x1h = v_add_wrap(v_add_wrap(x1h, x1h), v_add_wrap(x0h, x2h));
  1041	                        v_store(dst + i, v_reinterpret_as_s32(v_expand_low(x1l)));
  1042	                        v_store(dst + i + VTraits<v_int32>::vlanes(), v_reinterpret_as_s32(v_expand_high(x1l)));
  1043	                        v_store(dst + i + 2*VTraits<v_int32>::vlanes(), v_reinterpret_as_s32(v_expand_low(x1h)));
  1044	                        v_store(dst + i + 3*VTraits<v_int32>::vlanes(), v_reinterpret_as_s32(v_expand_high(x1h)));
  1045	                    }
  1046	                    if( i <= width - VTraits<v_uint16>::vlanes() )
  1047	                    {
  1048	                        v_uint16 x = vx_load_expand(src);
  1049	                        x = v_add_wrap(v_add_wrap(x, x), v_add_wrap(vx_load_expand(src - cn), vx_load_expand(src + cn)));
  1050	                        v_store(dst + i, v_reinterpret_as_s32(v_expand_low(x)));
  1051	                        v_store(dst + i + VTraits<v_int32>::vlanes(), v_reinterpret_as_s32(v_expand_high(x)));
  1052	                        i += VTraits<v_uint16>::vlanes(); src += VTraits<v_uint16>::vlanes();
  1053	                    }
  1054	                    if( i <= width - VTraits<v_uint32>::vlanes() )
  1055	                    {
  1056	                        v_uint32 x = vx_load_expand_q(src);
  1057	                        x = v_add(v_add(v_add(x, x), vx_load_expand_q(src - cn)), vx_load_expand_q(src + cn));
  1058	                        v_store(dst + i, v_reinterpret_as_s32(x));
  1059	                        i += VTraits<v_uint32>::vlanes();
  1060	                    }
  1061	                }
  1062	                else if( kx[0] == -2 && kx[1] == 1 )
  1063	                {
  1064	                    for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes(), src += VTraits<v_uint8>::vlanes() )
  1065	                    {
  1066	                        v_uint16 x0l, x0h, x1l, x1h, x2l, x2h;
  1067	                        v_expand(vx_load(src - cn), x0l, x0h);
  1068	                        v_expand(vx_load(src), x1l, x1h);
  1069	                        v_expand(vx_load(src + cn), x2l, x2h);
  1070	                        x1l = v_sub_wrap(v_add_wrap(x0l, x2l), v_add_wrap(x1l, x1l));
  1071	                        x1h = v_sub_wrap(v_add_wrap(x0h, x2h), v_add_wrap(x1h, x1h));
  1072	                        v_store(dst + i, v_expand_low(v_reinterpret_as_s16(x1l)));
  1073	                        v_store(dst + i + VTraits<v_int32>::vlanes(), v_expand_high(v_reinterpret_as_s16(x1l)));
  1074	                        v_store(dst + i + 2*VTraits<v_int32>::vlanes(), v_expand_low(v_reinterpret_as_s16(x1h)));
  1075	                        v_store(dst + i + 3*VTraits<v_int32>::vlanes(), v_expand_high(v_reinterpret_as_s16(x1h)));
  1076	                    }
  1077	                    if( i <= width - VTraits<v_uint16>::vlanes() )
  1078	                    {
  1079	                        v_uint16 x = vx_load_expand(src);
  1080	                        x = v_sub_wrap(v_add_wrap(vx_load_expand(src - cn), vx_load_expand(src + cn)), v_add_wrap(x, x));
  1081	                        v_store(dst + i, v_expand_low(v_reinterpret_as_s16(x)));
  1082	                        v_store(dst + i + VTraits<v_int32>::vlanes(), v_expand_high(v_reinterpret_as_s16(x)));
  1083	                        i += VTraits<v_uint16>::vlanes(); src += VTraits<v_uint16>::vlanes();
  1084	                    }
  1085	                    if( i <= width - VTraits<v_uint32>::vlanes() )
  1086	                    {
  1087	                        v_int32 x = v_reinterpret_as_s32(vx_load_expand_q(src));
  1088	                        x = v_sub(v_reinterpret_as_s32(v_add(vx_load_expand_q(src - cn), vx_load_expand_q(src + cn))), v_add(x, x));
  1089	                        v_store(dst + i, x);
  1090	                        i += VTraits<v_uint32>::vlanes();
  1091	                    }
  1092	                }
  1093	                else
  1094	                {
  1095	                    v_int16 k0 = vx_setall_s16((short)kx[0]);
  1096	                    v_int16 k1 = vx_setall_s16((short)kx[1]);
  1097	                    for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes(), src += VTraits<v_uint8>::vlanes() )
  1098	                    {
  1099	                        v_uint16 x0l, x0h, x1l, x1h, x2l, x2h;
  1100	                        v_expand(vx_load(src - cn), x0l, x0h);
  1101	                        v_expand(vx_load(src), x1l, x1h);
  1102	                        v_expand(vx_load(src + cn), x2l, x2h);
  1103	
  1104	                        v_int32 dl, dh;
  1105	                        v_int16 x0, x1;
  1106	                        v_mul_expand(v_reinterpret_as_s16(x1l), k0, dl, dh);
  1107	                        v_zip(v_reinterpret_as_s16(x0l), v_reinterpret_as_s16(x2l), x0, x1);
  1108	                        dl = v_add(dl, v_dotprod(x0, k1));
  1109	                        dh = v_add(dh, v_dotprod(x1, k1));
  1110	                        v_store(dst + i, dl);
  1111	                        v_store(dst + i + VTraits<v_int32>::vlanes(), dh);
  1112	
  1113	                        v_mul_expand(v_reinterpret_as_s16(x1h), k0, dl, dh);
  1114	                        v_zip(v_reinterpret_as_s16(x0h), v_reinterpret_as_s16(x2h), x0, x1);
  1115	                        dl = v_add(dl, v_dotprod(x0, k1));
  1116	                        dh = v_add(dh, v_dotprod(x1, k1));
  1117	                        v_store(dst + i + 2*VTraits<v_int32>::vlanes(), dl);
  1118	                        v_store(dst + i + 3*VTraits<v_int32>::vlanes(), dh);
  1119	                    }
  1120	                    if ( i <= width - VTraits<v_uint16>::vlanes() )
  1121	                    {
  1122	                        v_int32 dl, dh;
  1123	                        v_mul_expand(v_reinterpret_as_s16(vx_load_expand(src)), k0, dl, dh);
  1124	                        v_int16 x0, x1;
  1125	                        v_zip(v_reinterpret_as_s16(vx_load_expand(src - cn)), v_reinterpret_as_s16(vx_load_expand(src + cn)), x0, x1);
  1126	                        dl = v_add(dl, v_dotprod(x0, k1));
  1127	                        dh = v_add(dh, v_dotprod(x1, k1));
  1128	                        v_store(dst + i, dl);
  1129	                        v_store(dst + i + VTraits<v_int32>::vlanes(), dh);
  1130	                        i += VTraits<v_uint16>::vlanes(); src += VTraits<v_uint16>::vlanes();
  1131	                    }
  1132	                    if ( i <= width - VTraits<v_uint32>::vlanes() )
  1133	                    {
  1134	                        v_store(dst + i, v_muladd(v_reinterpret_as_s32(vx_load_expand_q(src)), vx_setall_s32(kx[0]), v_mul(v_reinterpret_as_s32(v_add(vx_load_expand_q(src - cn), vx_load_expand_q(src + cn))), vx_setall_s32(kx[1]))));
  1135	                        i += VTraits<v_uint32>::vlanes();
  1136	                    }
  1137	                }
  1138	            }
  1139	            else if( _ksize == 5 )
  1140	            {
  1141	                if( int16Sums )
  1142	                {
  1143	                    v_int16 k0 = vx_setall_s16((short)kx[0]);
  1144	                    v_int16 k1 = vx_setall_s16((short)kx[1]);
  1145	                    v_int16 k2 = vx_setall_s16((short)kx[2]);
  1146	                    for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes(), src += VTraits<v_uint8>::vlanes() )
  1147	                    {
  1148	                        v_uint16 c0, c1, a0, a1, b0, b1, d0, d1, e0, e1;
  1149	                        v_expand(vx_load(src), c0, c1);
  1150	                        v_expand(vx_load(src - cn), a0, a1);
  1151	                        v_expand(vx_load(src + cn), b0, b1);
  1152	                        v_expand(vx_load(src - 2*cn), d0, d1);
  1153	                        v_expand(vx_load(src + 2*cn), e0, e1);
  1154	
  1155	                        v_int16 sl = v_add_wrap(v_add_wrap(v_mul_wrap(v_reinterpret_as_s16(c0), k0),
  1156	                                                           v_mul_wrap(v_reinterpret_as_s16(v_add_wrap(a0, b0)), k1)),
  1157	                                                v_mul_wrap(v_reinterpret_as_s16(v_add_wrap(d0, e0)), k2));
  1158	                        v_int16 sh = v_add_wrap(v_add_wrap(v_mul_wrap(v_reinterpret_as_s16(c1), k0),
  1159	                                                           v_mul_wrap(v_reinterpret_as_s16(v_add_wrap(a1, b1)), k1)),
  1160	                                                v_mul_wrap(v_reinterpret_as_s16(v_add_wrap(d1, e1)), k2));
  1161	
  1162	                        v_store(dst + i, v_expand_low(sl));
  1163	                        v_store(dst + i + VTraits<v_int32>::vlanes(), v_expand_high(sl));
  1164	                        v_store(dst + i + 2*VTraits<v_int32>::vlanes(), v_expand_low(sh));
  1165	                        v_store(dst + i + 3*VTraits<v_int32>::vlanes(), v_expand_high(sh));
  1166	                    }
  1167	                    if( i <= width - VTraits<v_uint16>::vlanes() )
  1168	                    {
  1169	                        v_int16 s = v_add_wrap(v_add_wrap(v_mul_wrap(v_reinterpret_as_s16(vx_load_expand(src)), k0),
  1170	                                                          v_mul_wrap(v_reinterpret_as_s16(v_add_wrap(vx_load_expand(src - cn), vx_load_expand(src + cn))), k1)),
  1171	                                               v_mul_wrap(v_reinterpret_as_s16(v_add_wrap(vx_load_expand(src - 2*cn), vx_load_expand(src + 2*cn))), k2));
  1172	                        v_store(dst + i, v_expand_low(s));
  1173	                        v_store(dst + i + VTraits<v_int32>::vlanes(), v_expand_high(s));
  1174	                        i += VTraits<v_uint16>::vlanes(); src += VTraits<v_uint16>::vlanes();
  1175	                    }
  1176	                    if( i <= width - VTraits<v_uint32>::vlanes() )
  1177	                    {
  1178	                        v_store(dst + i, v_muladd(v_reinterpret_as_s32(vx_load_expand_q(src)), vx_setall_s32(kx[0]),
  1179	                                         v_muladd(v_reinterpret_as_s32(v_add(vx_load_expand_q(src - cn), vx_load_expand_q(src + cn))), vx_setall_s32(kx[1]),
  1180	                                                  v_mul(v_reinterpret_as_s32(v_add(vx_load_expand_q(src - 2 * cn), vx_load_expand_q(src + 2 * cn))), vx_setall_s32(kx[2])))));
  1181	                        i += VTraits<v_uint32>::vlanes();
  1182	                    }
  1183	                }
  1184	                else
  1185	                {
  1186	                    v_int16 k0 = vx_setall_s16((short)(kx[0]));
  1187	                    v_int16 k12 = v_reinterpret_as_s16(vx_setall_s32((kx[1] & 0xFFFF) | (kx[2] << 16)));
  1188	                    for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes(), src += VTraits<v_uint8>::vlanes() )
  1189	                    {
  1190	                        v_int32 x0, x1, x2, x3;
  1191	                        v_uint16 x0l, x0h, x1l, x1h, x2l, x2h, x3l, x3h;
  1192	                        v_int16 xl, xh;
  1193	
  1194	                        v_expand(vx_load(src), x0l, x0h);
  1195	                        v_mul_expand(v_reinterpret_as_s16(x0l), k0, x0, x1);
  1196	                        v_mul_expand(v_reinterpret_as_s16(x0h), k0, x2, x3);
  1197	
  1198	                        v_expand(vx_load(src - cn), x0l, x0h);
  1199	                        v_expand(vx_load(src + cn), x1l, x1h);
  1200	                        v_expand(vx_load(src - 2*cn), x2l, x2h);
  1201	                        v_expand(vx_load(src + 2*cn), x3l, x3h);
  1202	                        v_zip(v_reinterpret_as_s16(v_add(x0l, x1l)), v_reinterpret_as_s16(v_add(x2l, x3l)), xl, xh);
  1203	                        x0 = v_add(x0, v_dotprod(xl, k12));
  1204	                        x1 = v_add(x1, v_dotprod(xh, k12));
  1205	                        v_zip(v_reinterpret_as_s16(v_add(x0h, x1h)), v_reinterpret_as_s16(v_add(x2h, x3h)), xl, xh);
  1206	                        x2 = v_add(x2, v_dotprod(xl, k12));
  1207	                        x3 = v_add(x3, v_dotprod(xh, k12));
  1208	
  1209	                        v_store(dst + i, x0);
  1210	                        v_store(dst + i + VTraits<v_int32>::vlanes(), x1);
  1211	                        v_store(dst + i + 2*VTraits<v_int32>::vlanes(), x2);
  1212	                        v_store(dst + i + 3*VTraits<v_int32>::vlanes(), x3);
  1213	                    }
  1214	                    if( i <= width - VTraits<v_uint16>::vlanes() )
  1215	                    {
  1216	                        v_int32 x1, x2;
  1217	                        v_mul_expand(v_reinterpret_as_s16(vx_load_expand(src)), k0, x1, x2);
  1218	
  1219	                        v_int16 xl, xh;
  1220	                        v_zip(v_reinterpret_as_s16(v_add(vx_load_expand(src - cn), vx_load_expand(src + cn))), v_reinterpret_as_s16(v_add(vx_load_expand(src - 2 * cn), vx_load_expand(src + 2 * cn))), xl, xh);
  1221	                        x1 = v_add(x1, v_dotprod(xl, k12));
  1222	                        x2 = v_add(x2, v_dotprod(xh, k12));
  1223	
  1224	                        v_store(dst + i, x1);
  1225	                        v_store(dst + i + VTraits<v_int32>::vlanes(), x2);
  1226	                        i += VTraits<v_uint16>::vlanes(), src += VTraits<v_uint16>::vlanes();
  1227	                    }
  1228	                    if( i <= width - VTraits<v_uint32>::vlanes() )
  1229	                    {
  1230	                        v_store(dst + i, v_muladd(v_reinterpret_as_s32(vx_load_expand_q(src)), vx_setall_s32(kx[0]),
  1231	                                         v_muladd(v_reinterpret_as_s32(v_add(vx_load_expand_q(src - cn), vx_load_expand_q(src + cn))), vx_setall_s32(kx[1]),
  1232	                                                  v_mul(v_reinterpret_as_s32(v_add(vx_load_expand_q(src - 2 * cn), vx_load_expand_q(src + 2 * cn))), vx_setall_s32(kx[2])))));
  1233	                        i += VTraits<v_uint32>::vlanes();
  1234	                    }
  1235	                }
  1236	            }
  1237	            else
  1238	            {
  1239	                v_int16 k0 = vx_setall_s16((short)(kx[0]));
  1240	                for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes(), src += VTraits<v_uint8>::vlanes() )
  1241	                {
  1242	                    v_uint8 v_src = vx_load(src);
  1243	                    v_int32 s0, s1, s2, s3;
  1244	                    v_mul_expand(v_reinterpret_as_s16(v_expand_low(v_src)), k0, s0, s1);
  1245	                    v_mul_expand(v_reinterpret_as_s16(v_expand_high(v_src)), k0, s2, s3);
  1246	                    for (k = 1, j = cn; k <= _ksize / 2 - 1; k += 2, j += 2 * cn)
  1247	                    {
  1248	                        v_int16 k12 = v_reinterpret_as_s16(vx_setall_s32((kx[k] & 0xFFFF) | (kx[k + 1] << 16)));
  1249	
  1250	                        v_uint8 v_src0 = vx_load(src - j);
  1251	                        v_uint8 v_src1 = vx_load(src - j - cn);
  1252	                        v_uint8 v_src2 = vx_load(src + j);
  1253	                        v_uint8 v_src3 = vx_load(src + j + cn);
  1254	
  1255	                        v_int16 xl, xh;
  1256	                        v_zip(v_reinterpret_as_s16(v_add(v_expand_low(v_src0), v_expand_low(v_src2))), v_reinterpret_as_s16(v_add(v_expand_low(v_src1), v_expand_low(v_src3))), xl, xh);
  1257	                        s0 = v_add(s0, v_dotprod(xl, k12));
  1258	                        s1 = v_add(s1, v_dotprod(xh, k12));
  1259	                        v_zip(v_reinterpret_as_s16(v_add(v_expand_high(v_src0), v_expand_high(v_src2))), v_reinterpret_as_s16(v_add(v_expand_high(v_src1), v_expand_high(v_src3))), xl, xh);
  1260	                        s2 = v_add(s2, v_dotprod(xl, k12));
  1261	                        s3 = v_add(s3, v_dotprod(xh, k12));
  1262	                    }
  1263	                    if( k < _ksize / 2 + 1 )
  1264	                    {
  1265	                        v_int16 k1 = vx_setall_s16((short)(kx[k]));
  1266	
  1267	                        v_uint8 v_src0 = vx_load(src - j);
  1268	                        v_uint8 v_src1 = vx_load(src + j);
  1269	
  1270	                        v_int16 xl, xh;
  1271	                        v_zip(v_reinterpret_as_s16(v_expand_low(v_src0)), v_reinterpret_as_s16(v_expand_low(v_src1)), xl, xh);
  1272	                        s0 = v_add(s0, v_dotprod(xl, k1));
  1273	                        s1 = v_add(s1, v_dotprod(xh, k1));
  1274	                        v_zip(v_reinterpret_as_s16(v_expand_high(v_src0)), v_reinterpret_as_s16(v_expand_high(v_src1)), xl, xh);
  1275	                        s2 = v_add(s2, v_dotprod(xl, k1));
  1276	                        s3 = v_add(s3, v_dotprod(xh, k1));
  1277	                    }
  1278	                    v_store(dst + i, s0);
  1279	                    v_store(dst + i + VTraits<v_int32>::vlanes(), s1);
  1280	                    v_store(dst + i + 2*VTraits<v_int32>::vlanes(), s2);
  1281	                    v_store(dst + i + 3*VTraits<v_int32>::vlanes(), s3);
  1282	                }
  1283	                if( i <= width - VTraits<v_uint16>::vlanes() )
  1284	                {
  1285	                    v_int32 s0, s1;
  1286	                    v_mul_expand(v_reinterpret_as_s16(vx_load_expand(src)), k0, s0, s1);
  1287	                    for (k = 1, j = cn; k <= _ksize / 2 - 1; k+=2, j += 2*cn)
  1288	                    {
  1289	                        v_int16 xl, xh;
  1290	                        v_zip(v_reinterpret_as_s16(v_add(vx_load_expand(src - j), vx_load_expand(src + j))), v_reinterpret_as_s16(v_add(vx_load_expand(src - j - cn), vx_load_expand(src + j + cn))), xl, xh);
  1291	                        v_int16 k12 = v_reinterpret_as_s16(vx_setall_s32((kx[k] & 0xFFFF) | (kx[k+1] << 16)));
  1292	                        s0 = v_add(s0, v_dotprod(xl, k12));
  1293	                        s1 = v_add(s1, v_dotprod(xh, k12));
  1294	                    }
  1295	                    if ( k < _ksize / 2 + 1 )
  1296	                    {
  1297	                        v_int16 xl, xh;
  1298	                        v_zip(v_reinterpret_as_s16(vx_load_expand(src - j)), v_reinterpret_as_s16(vx_load_expand(src + j)), xl, xh);
  1299	                        v_int16 k1 = vx_setall_s16((short)(kx[k]));
  1300	                        s0 = v_add(s0, v_dotprod(xl, k1));
  1301	                        s1 = v_add(s1, v_dotprod(xh, k1));
  1302	                    }
  1303	                    v_store(dst + i, s0);
  1304	                    v_store(dst + i + VTraits<v_int32>::vlanes(), s1);
  1305	                    i += VTraits<v_uint16>::vlanes(); src += VTraits<v_uint16>::vlanes();
  1306	                }
  1307	                if( i <= width - VTraits<v_uint32>::vlanes() )
  1308	                {
  1309	                    v_int32 s0 = v_mul(v_reinterpret_as_s32(vx_load_expand_q(src)), vx_setall_s32(kx[0]));
  1310	                    for( k = 1, j = cn; k < _ksize / 2 + 1; k++, j += cn )
  1311	                        s0 = v_muladd(v_reinterpret_as_s32(v_add(vx_load_expand_q(src - j), vx_load_expand_q(src + j))), vx_setall_s32(kx[k]), s0);
  1312	                    v_store(dst + i, s0);
  1313	                    i += VTraits<v_uint32>::vlanes();
  1314	                }
  1315	            }
  1316	        }
  1317	        else
  1318	        {
  1319	            if( _ksize == 3 )
  1320	            {
  1321	                if( kx[0] == 0 && kx[1] == 1 )
  1322	                {
  1323	                    for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes(), src += VTraits<v_uint8>::vlanes() )
  1324	                    {
  1325	                        v_uint16 x0l, x0h, x2l, x2h;
  1326	                        v_expand(vx_load(src - cn), x0l, x0h);
  1327	                        v_expand(vx_load(src + cn), x2l, x2h);
  1328	                        v_int16 dl = v_reinterpret_as_s16(v_sub_wrap(x2l, x0l));
  1329	                        v_int16 dh = v_reinterpret_as_s16(v_sub_wrap(x2h, x0h));
  1330	                        v_store(dst + i, v_expand_low(dl));
  1331	                        v_store(dst + i + VTraits<v_int32>::vlanes(), v_expand_high(dl));
  1332	                        v_store(dst + i + 2*VTraits<v_int32>::vlanes(), v_expand_low(dh));
  1333	                        v_store(dst + i + 3*VTraits<v_int32>::vlanes(), v_expand_high(dh));
  1334	                    }
  1335	                    if( i <= width - VTraits<v_uint16>::vlanes() )
  1336	                    {
  1337	                        v_int16 dl = v_reinterpret_as_s16(v_sub_wrap(vx_load_expand(src + cn), vx_load_expand(src - cn)));
  1338	                        v_store(dst + i, v_expand_low(dl));
  1339	                        v_store(dst + i + VTraits<v_int32>::vlanes(), v_expand_high(dl));
  1340	                        i += VTraits<v_uint16>::vlanes(); src += VTraits<v_uint16>::vlanes();
  1341	                    }
  1342	                    if (i <= width - VTraits<v_uint32>::vlanes())
  1343	                    {
  1344	                        v_store(dst + i, v_sub(v_reinterpret_as_s32(vx_load_expand_q(src + cn)), v_reinterpret_as_s32(vx_load_expand_q(src - cn))));
  1345	                        i += VTraits<v_uint32>::vlanes();
  1346	                    }
  1347	                }
  1348	                else
  1349	                {
  1350	                    v_int16 k0 = v_reinterpret_as_s16(vx_setall_s32((kx[1] & 0xFFFF) | (-kx[1] << 16)));
  1351	                    for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes(), src += VTraits<v_uint8>::vlanes() )
  1352	                    {
  1353	                        v_uint16 x0l, x0h, x2l, x2h;
  1354	                        v_expand(vx_load(src - cn), x0l, x0h);
  1355	                        v_expand(vx_load(src + cn), x2l, x2h);
  1356	                        v_int16 xl, xh;
  1357	                        v_zip(v_reinterpret_as_s16(x2l), v_reinterpret_as_s16(x0l), xl, xh);
  1358	                        v_store(dst + i, v_dotprod(xl, k0));
  1359	                        v_store(dst + i + VTraits<v_int32>::vlanes(), v_dotprod(xh, k0));
  1360	                        v_zip(v_reinterpret_as_s16(x2h), v_reinterpret_as_s16(x0h), xl, xh);
  1361	                        v_store(dst + i + 2*VTraits<v_int32>::vlanes(), v_dotprod(xl, k0));
  1362	                        v_store(dst + i + 3*VTraits<v_int32>::vlanes(), v_dotprod(xh, k0));
  1363	                    }
  1364	                    if( i <= width - VTraits<v_uint16>::vlanes() )
  1365	                    {
  1366	                        v_int16 xl, xh;
  1367	                        v_zip(v_reinterpret_as_s16(vx_load_expand(src + cn)), v_reinterpret_as_s16(vx_load_expand(src - cn)), xl, xh);
  1368	                        v_store(dst + i, v_dotprod(xl, k0));
  1369	                        v_store(dst + i + VTraits<v_int32>::vlanes(), v_dotprod(xh, k0));
  1370	                        i += VTraits<v_uint16>::vlanes(); src += VTraits<v_uint16>::vlanes();
  1371	                    }
  1372	                    if (i <= width - VTraits<v_uint32>::vlanes())
  1373	                    {
  1374	                        v_store(dst + i, v_muladd(v_reinterpret_as_s32(vx_load_expand_q(src + cn)), vx_setall_s32(kx[1]), v_mul(v_reinterpret_as_s32(vx_load_expand_q(src - cn)), vx_setall_s32(-kx[1]))));
  1375	                        i += VTraits<v_uint32>::vlanes();
  1376	                    }
  1377	                }
  1378	            }
  1379	            else if( _ksize == 5 )
  1380	            {
  1381	                v_int16 k0 = v_reinterpret_as_s16(vx_setall_s32((kx[1] & 0xFFFF) | (kx[2] << 16)));
  1382	                for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes(), src += VTraits<v_uint8>::vlanes() )
  1383	                {
  1384	                    v_uint16 x0l, x0h, x1l, x1h, x2l, x2h, x3l, x3h;
  1385	                    v_expand(vx_load(src - cn), x0l, x0h);
  1386	                    v_expand(vx_load(src - 2*cn), x1l, x1h);
  1387	                    v_expand(vx_load(src + cn), x2l, x2h);
  1388	                    v_expand(vx_load(src + 2*cn), x3l, x3h);
  1389	                    v_int16 x0, x1;
  1390	                    v_zip(v_reinterpret_as_s16(v_sub_wrap(x2l, x0l)), v_reinterpret_as_s16(v_sub_wrap(x3l, x1l)), x0, x1);
  1391	                    v_store(dst + i, v_dotprod(x0, k0));
  1392	                    v_store(dst + i + VTraits<v_int32>::vlanes(), v_dotprod(x1, k0));
  1393	                    v_zip(v_reinterpret_as_s16(v_sub_wrap(x2h, x0h)), v_reinterpret_as_s16(v_sub_wrap(x3h, x1h)), x0, x1);
  1394	                    v_store(dst + i + 2*VTraits<v_int32>::vlanes(), v_dotprod(x0, k0));
  1395	                    v_store(dst + i + 3*VTraits<v_int32>::vlanes(), v_dotprod(x1, k0));
  1396	                }
  1397	                if( i <= width - VTraits<v_uint16>::vlanes() )
  1398	                {
  1399	                    v_int16 x0, x1;
  1400	                    v_zip(v_reinterpret_as_s16(v_sub_wrap(vx_load_expand(src + cn), vx_load_expand(src - cn))),
  1401	                          v_reinterpret_as_s16(v_sub_wrap(vx_load_expand(src + 2*cn), vx_load_expand(src - 2*cn))), x0, x1);
  1402	                    v_store(dst + i, v_dotprod(x0, k0));
  1403	                    v_store(dst + i + VTraits<v_int32>::vlanes(), v_dotprod(x1, k0));
  1404	                    i += VTraits<v_uint16>::vlanes(); src += VTraits<v_uint16>::vlanes();
  1405	                }
  1406	                if( i <= width - VTraits<v_uint32>::vlanes() )
  1407	                {
  1408	                    v_store(dst + i, v_muladd(v_sub(v_reinterpret_as_s32(vx_load_expand_q(src + cn)), v_reinterpret_as_s32(vx_load_expand_q(src - cn))), vx_setall_s32(kx[1]),
  1409	                                             v_mul(v_sub(v_reinterpret_as_s32(vx_load_expand_q(src + 2 * cn)), v_reinterpret_as_s32(vx_load_expand_q(src - 2 * cn))), vx_setall_s32(kx[2]))));
  1410	                    i += VTraits<v_uint32>::vlanes();
  1411	                }
  1412	            }
  1413	            else
  1414	            {
  1415	                v_int16 k0 = vx_setall_s16((short)(kx[0]));
  1416	                for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes(), src += VTraits<v_uint8>::vlanes() )
  1417	                {
  1418	                    v_uint8 v_src = vx_load(src);
  1419	                    v_int32 s0, s1, s2, s3;
  1420	                    v_mul_expand(v_reinterpret_as_s16(v_expand_low(v_src)), k0, s0, s1);
  1421	                    v_mul_expand(v_reinterpret_as_s16(v_expand_high(v_src)), k0, s2, s3);
  1422	                    for( k = 1, j = cn; k <= _ksize / 2 - 1; k += 2, j += 2 * cn )
  1423	                    {
  1424	                        v_int16 k12 = v_reinterpret_as_s16(vx_setall_s32((kx[k] & 0xFFFF) | (kx[k + 1] << 16)));
  1425	
  1426	                        v_uint8 v_src0 = vx_load(src - j);
  1427	                        v_uint8 v_src1 = vx_load(src - j - cn);
  1428	                        v_uint8 v_src2 = vx_load(src + j);
  1429	                        v_uint8 v_src3 = vx_load(src + j + cn);
  1430	
  1431	                        v_int16 xl, xh;
  1432	                        v_zip(v_reinterpret_as_s16(v_sub_wrap(v_expand_low(v_src2), v_expand_low(v_src0))), v_reinterpret_as_s16(v_sub_wrap(v_expand_low(v_src3), v_expand_low(v_src1))), xl, xh);
  1433	                        s0 = v_add(s0, v_dotprod(xl, k12));
  1434	                        s1 = v_add(s1, v_dotprod(xh, k12));
  1435	                        v_zip(v_reinterpret_as_s16(v_sub_wrap(v_expand_high(v_src2), v_expand_high(v_src0))), v_reinterpret_as_s16(v_sub_wrap(v_expand_high(v_src3), v_expand_high(v_src1))), xl, xh);
  1436	                        s2 = v_add(s2, v_dotprod(xl, k12));
  1437	                        s3 = v_add(s3, v_dotprod(xh, k12));
  1438	                    }
  1439	                    if( k < _ksize / 2 + 1 )
  1440	                    {
  1441	                        v_int16 k12 = v_reinterpret_as_s16(vx_setall_s32((kx[k] & 0xFFFF) | (-kx[k] << 16)));
  1442	                        v_uint8 v_src0 = vx_load(src - j);
  1443	                        v_uint8 v_src1 = vx_load(src + j);
  1444	
  1445	                        v_int16 xl, xh;
  1446	                        v_zip(v_reinterpret_as_s16(v_expand_low(v_src1)), v_reinterpret_as_s16(v_expand_low(v_src0)), xl, xh);
  1447	                        s0 = v_add(s0, v_dotprod(xl, k12));
  1448	                        s1 = v_add(s1, v_dotprod(xh, k12));
  1449	                        v_zip(v_reinterpret_as_s16(v_expand_high(v_src1)), v_reinterpret_as_s16(v_expand_high(v_src0)), xl, xh);
  1450	                        s2 = v_add(s2, v_dotprod(xl, k12));
  1451	                        s3 = v_add(s3, v_dotprod(xh, k12));
  1452	                    }
  1453	                    v_store(dst + i, s0);
  1454	                    v_store(dst + i + VTraits<v_int32>::vlanes(), s1);
  1455	                    v_store(dst + i + 2*VTraits<v_int32>::vlanes(), s2);
  1456	                    v_store(dst + i + 3*VTraits<v_int32>::vlanes(), s3);
  1457	                }
  1458	                if( i <= width - VTraits<v_uint16>::vlanes() )
  1459	                {
  1460	                    v_int32 s0, s1;
  1461	                    v_mul_expand(v_reinterpret_as_s16(vx_load_expand(src)), k0, s0, s1);
  1462	                    for( k = 1, j = cn; k <= _ksize / 2 - 1; k += 2, j += 2 * cn )
  1463	                    {
  1464	                        v_int16 xl, xh;
  1465	                        v_zip(v_reinterpret_as_s16(v_sub_wrap(vx_load_expand(src + j), vx_load_expand(src - j))), v_reinterpret_as_s16(v_sub_wrap(vx_load_expand(src + j + cn), vx_load_expand(src - j - cn))), xl, xh);
  1466	                        v_int16 k12 = v_reinterpret_as_s16(vx_setall_s32((kx[k] & 0xFFFF) | (kx[k + 1] << 16)));
  1467	                        s0 = v_add(s0, v_dotprod(xl, k12));
  1468	                        s1 = v_add(s1, v_dotprod(xh, k12));
  1469	                    }
  1470	                    if( k < _ksize / 2 + 1 )
  1471	                    {
  1472	                        v_int16 k1 = v_reinterpret_as_s16(vx_setall_s32((kx[k] & 0xFFFF) | (-kx[k] << 16)));
  1473	                        v_int16 xl, xh;
  1474	                        v_zip(v_reinterpret_as_s16(vx_load_expand(src + j)), v_reinterpret_as_s16(vx_load_expand(src - j)), xl, xh);
  1475	                        s0 = v_add(s0, v_dotprod(xl, k1));
  1476	                        s1 = v_add(s1, v_dotprod(xh, k1));
  1477	                    }
  1478	                    v_store(dst + i, s0);
  1479	                    v_store(dst + i + VTraits<v_int32>::vlanes(), s1);
  1480	                    i += VTraits<v_uint16>::vlanes(); src += VTraits<v_uint16>::vlanes();
  1481	                }
  1482	                if( i <= width - VTraits<v_uint32>::vlanes() )
  1483	                {
  1484	                    v_int32 s0 = v_mul(v_reinterpret_as_s32(vx_load_expand_q(src)), vx_setall_s32(kx[0]));
  1485	                    for (k = 1, j = cn; k < _ksize / 2 + 1; k++, j += cn)
  1486	                        s0 = v_muladd(v_sub(v_reinterpret_as_s32(vx_load_expand_q(src + j)), v_reinterpret_as_s32(vx_load_expand_q(src - j))), vx_setall_s32(kx[k]), s0);
  1487	                    v_store(dst + i, s0);
  1488	                    i += VTraits<v_uint32>::vlanes();
  1489	                }
  1490	            }
  1491	        }
  1492	        return i;
  1493	    }
  1494	
  1495	    Mat kernel;
  1496	    int symmetryType;
  1497	    bool smallValues;
  1498	    bool int16Sums;
  1499	};
  1500	
  1501	
  1502	struct SymmColumnVec_32s8u
  1503	{
  1504	    SymmColumnVec_32s8u() { symmetryType=0; delta = 0; }
  1505	    SymmColumnVec_32s8u(const Mat& _kernel, int _symmetryType, int _bits, double _delta)
  1506	    {
  1507	        symmetryType = _symmetryType;
  1508	        _kernel.convertTo(kernel, CV_32F, 1./(1 << _bits), 0);
  1509	        delta = (float)(_delta/(1 << _bits));
  1510	        CV_Assert( (symmetryType & (KERNEL_SYMMETRICAL | KERNEL_ASYMMETRICAL)) != 0 );
  1511	    }
  1512	
  1513	    int operator()(const uchar** _src, uchar* dst, int width) const
  1514	    {
  1515	        CV_INSTRUMENT_REGION();
  1516	
  1517	        int _ksize = kernel.rows + kernel.cols - 1;
  1518	        if( _ksize == 1 )
  1519	            return 0;
  1520	        int ksize2 = _ksize/2;
  1521	        const float* ky = kernel.ptr<float>() + ksize2;
  1522	        int i = 0, k;
  1523	        bool symmetrical = (symmetryType & KERNEL_SYMMETRICAL) != 0;
  1524	        const int** src = (const int**)_src;
  1525	
  1526	        v_float32 d4 = vx_setall_f32(delta);
  1527	        if( symmetrical )
  1528	        {
  1529	            v_float32 f0 = vx_setall_f32(ky[0]);
  1530	            v_float32 f1 = vx_setall_f32(ky[1]);
  1531	            for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes() )
  1532	            {
  1533	                const int* S = src[0] + i;
  1534	                v_float32 s0 = v_muladd(v_cvt_f32(vx_load(S)), f0, d4);
  1535	                v_float32 s1 = v_muladd(v_cvt_f32(vx_load(S + VTraits<v_int32>::vlanes())), f0, d4);
  1536	                v_float32 s2 = v_muladd(v_cvt_f32(vx_load(S + 2*VTraits<v_int32>::vlanes())), f0, d4);
  1537	                v_float32 s3 = v_muladd(v_cvt_f32(vx_load(S + 3*VTraits<v_int32>::vlanes())), f0, d4);
  1538	                const int* S0 = src[1] + i;
  1539	                const int* S1 = src[-1] + i;
  1540	                s0 = v_muladd(v_cvt_f32(v_add(vx_load(S0), vx_load(S1))), f1, s0);
  1541	                s1 = v_muladd(v_cvt_f32(v_add(vx_load(S0 + VTraits<v_int32>::vlanes()), vx_load(S1 + VTraits<v_int32>::vlanes()))), f1, s1);
  1542	                s2 = v_muladd(v_cvt_f32(v_add(vx_load(S0 + 2 * VTraits<v_int32>::vlanes()), vx_load(S1 + 2 * VTraits<v_int32>::vlanes()))), f1, s2);
  1543	                s3 = v_muladd(v_cvt_f32(v_add(vx_load(S0 + 3 * VTraits<v_int32>::vlanes()), vx_load(S1 + 3 * VTraits<v_int32>::vlanes()))), f1, s3);
  1544	                for( k = 2; k <= ksize2; k++ )
  1545	                {
  1546	                    v_float32 f = vx_setall_f32(ky[k]);
  1547	                    S0 = src[k] + i;
  1548	                    S1 = src[-k] + i;
  1549	                    s0 = v_muladd(v_cvt_f32(v_add(vx_load(S0), vx_load(S1))), f, s0);
  1550	                    s1 = v_muladd(v_cvt_f32(v_add(vx_load(S0 + VTraits<v_int32>::vlanes()), vx_load(S1 + VTraits<v_int32>::vlanes()))), f, s1);
  1551	                    s2 = v_muladd(v_cvt_f32(v_add(vx_load(S0 + 2 * VTraits<v_int32>::vlanes()), vx_load(S1 + 2 * VTraits<v_int32>::vlanes()))), f, s2);
  1552	                    s3 = v_muladd(v_cvt_f32(v_add(vx_load(S0 + 3 * VTraits<v_int32>::vlanes()), vx_load(S1 + 3 * VTraits<v_int32>::vlanes()))), f, s3);
  1553	                }
  1554	                v_store(dst + i, v_pack_u(v_pack(v_round(s0), v_round(s1)), v_pack(v_round(s2), v_round(s3))));
  1555	            }
  1556	            if( i <= width - VTraits<v_uint16>::vlanes() )
  1557	            {
  1558	                const int* S = src[0] + i;
  1559	                v_float32 s0 = v_muladd(v_cvt_f32(vx_load(S)), f0, d4);
  1560	                v_float32 s1 = v_muladd(v_cvt_f32(vx_load(S + VTraits<v_int32>::vlanes())), f0, d4);
  1561	                const int* S0 = src[1] + i;
  1562	                const int* S1 = src[-1] + i;
  1563	                s0 = v_muladd(v_cvt_f32(v_add(vx_load(S0), vx_load(S1))), f1, s0);
  1564	                s1 = v_muladd(v_cvt_f32(v_add(vx_load(S0 + VTraits<v_int32>::vlanes()), vx_load(S1 + VTraits<v_int32>::vlanes()))), f1, s1);
  1565	                for( k = 2; k <= ksize2; k++ )
  1566	                {
  1567	                    v_float32 f = vx_setall_f32(ky[k]);
  1568	                    S0 = src[k] + i;
  1569	                    S1 = src[-k] + i;
  1570	                    s0 = v_muladd(v_cvt_f32(v_add(vx_load(S0), vx_load(S1))), f, s0);
  1571	                    s1 = v_muladd(v_cvt_f32(v_add(vx_load(S0 + VTraits<v_int32>::vlanes()), vx_load(S1 + VTraits<v_int32>::vlanes()))), f, s1);
  1572	                }
  1573	                v_pack_u_store(dst + i, v_pack(v_round(s0), v_round(s1)));
  1574	                i += VTraits<v_uint16>::vlanes();
  1575	            }
  1576	        }
  1577	        else
  1578	        {
  1579	            v_float32 f1 = vx_setall_f32(ky[1]);
  1580	            for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes() )
  1581	            {
  1582	                const int* S0 = src[1] + i;
  1583	                const int* S1 = src[-1] + i;
  1584	                v_float32 s0 = v_muladd(v_cvt_f32(v_sub(vx_load(S0), vx_load(S1))), f1, d4);
  1585	                v_float32 s1 = v_muladd(v_cvt_f32(v_sub(vx_load(S0 + VTraits<v_int32>::vlanes()), vx_load(S1 + VTraits<v_int32>::vlanes()))), f1, d4);
  1586	                v_float32 s2 = v_muladd(v_cvt_f32(v_sub(vx_load(S0 + 2 * VTraits<v_int32>::vlanes()), vx_load(S1 + 2 * VTraits<v_int32>::vlanes()))), f1, d4);
  1587	                v_float32 s3 = v_muladd(v_cvt_f32(v_sub(vx_load(S0 + 3 * VTraits<v_int32>::vlanes()), vx_load(S1 + 3 * VTraits<v_int32>::vlanes()))), f1, d4);
  1588	                for ( k = 2; k <= ksize2; k++ )
  1589	                {
  1590	                    v_float32 f = vx_setall_f32(ky[k]);
  1591	                    S0 = src[k] + i;
  1592	                    S1 = src[-k] + i;
  1593	                    s0 = v_muladd(v_cvt_f32(v_sub(vx_load(S0), vx_load(S1))), f, s0);
  1594	                    s1 = v_muladd(v_cvt_f32(v_sub(vx_load(S0 + VTraits<v_int32>::vlanes()), vx_load(S1 + VTraits<v_int32>::vlanes()))), f, s1);
  1595	                    s2 = v_muladd(v_cvt_f32(v_sub(vx_load(S0 + 2 * VTraits<v_int32>::vlanes()), vx_load(S1 + 2 * VTraits<v_int32>::vlanes()))), f, s2);
  1596	                    s3 = v_muladd(v_cvt_f32(v_sub(vx_load(S0 + 3 * VTraits<v_int32>::vlanes()), vx_load(S1 + 3 * VTraits<v_int32>::vlanes()))), f, s3);
  1597	                }
  1598	                v_store(dst + i, v_pack_u(v_pack(v_round(s0), v_round(s1)), v_pack(v_round(s2), v_round(s3))));
  1599	            }
  1600	            if( i <= width - VTraits<v_uint16>::vlanes() )
  1601	            {
  1602	                const int* S0 = src[1] + i;
  1603	                const int* S1 = src[-1] + i;
  1604	                v_float32 s0 = v_muladd(v_cvt_f32(v_sub(vx_load(S0), vx_load(S1))), f1, d4);
  1605	                v_float32 s1 = v_muladd(v_cvt_f32(v_sub(vx_load(S0 + VTraits<v_int32>::vlanes()), vx_load(S1 + VTraits<v_int32>::vlanes()))), f1, d4);
  1606	                for ( k = 2; k <= ksize2; k++ )
  1607	                {
  1608	                    v_float32 f = vx_setall_f32(ky[k]);
  1609	                    S0 = src[k] + i;
  1610	                    S1 = src[-k] + i;
  1611	                    s0 = v_muladd(v_cvt_f32(v_sub(vx_load(S0), vx_load(S1))), f, s0);
  1612	                    s1 = v_muladd(v_cvt_f32(v_sub(vx_load(S0 + VTraits<v_int32>::vlanes()), vx_load(S1 + VTraits<v_int32>::vlanes()))), f, s1);
  1613	                }
  1614	                v_pack_u_store(dst + i, v_pack(v_round(s0), v_round(s1)));
  1615	                i += VTraits<v_uint16>::vlanes();
  1616	            }
  1617	        }
  1618	        return i;
  1619	    }
  1620	
  1621	    int symmetryType;
  1622	    float delta;
  1623	    Mat kernel;
  1624	};
  1625	
  1626	struct SymmColumnVec_32f8u
  1627	{
  1628	    SymmColumnVec_32f8u() { symmetryType = 0; delta = 0; }
  1629	    SymmColumnVec_32f8u(const Mat& _kernel, int _symmetryType, int, double _delta)
  1630	    {
  1631	        symmetryType = _symmetryType;
  1632	        kernel = _kernel;
  1633	        delta = (float)_delta;
  1634	        CV_Assert( (symmetryType & (KERNEL_SYMMETRICAL | KERNEL_ASYMMETRICAL)) != 0 );
  1635	    }
  1636	
  1637	    int operator()(const uchar** _src, uchar* _dst, int width) const
  1638	    {
  1639	        CV_INSTRUMENT_REGION();
  1640	
  1641	        int _ksize = kernel.rows + kernel.cols - 1;
  1642	        if( _ksize == 1 ) return 0;
  1643	        const int ksize2 = _ksize / 2;
  1644	        const float* ky = kernel.ptr<float>() + ksize2;
  1645	        int i = 0, k;
  1646	        bool symmetrical = (symmetryType & KERNEL_SYMMETRICAL) != 0;
  1647	        const float** src = (const float**)_src;
  1648	
  1649	        if( symmetrical )
  1650	        {
  1651	            for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes() )
  1652	            {
  1653	                v_float32 v_ky0 = vx_setall_f32(ky[0]);
  1654	                v_float32 v32_delta = vx_setall_f32(delta);
  1655	                const float* S = src[0] + i;
  1656	                v_float32 s0 = v_muladd(v_ky0, vx_load(S), v32_delta);
  1657	                v_float32 s1 = v_muladd(v_ky0, vx_load(S + VTraits<v_float32>::vlanes()), v32_delta);
  1658	                v_float32 s2 = v_muladd(v_ky0, vx_load(S + 2*VTraits<v_float32>::vlanes()), v32_delta);
  1659	                v_float32 s3 = v_muladd(v_ky0, vx_load(S + 3*VTraits<v_float32>::vlanes()), v32_delta);
  1660	                for( k = 1; k <= ksize2; k++ )
  1661	                {
  1662	                    v_float32 v_kyk = vx_setall_f32(ky[k]);
  1663	                    const float* S0 = src[k] + i;
  1664	                    const float* S1 = src[-k] + i;
  1665	                    s0 = v_muladd(v_kyk, v_add(vx_load(S0), vx_load(S1)), s0);
  1666	                    s1 = v_muladd(v_kyk, v_add(vx_load(S0 + VTraits<v_float32>::vlanes()), vx_load(S1 + VTraits<v_float32>::vlanes())), s1);
  1667	                    s2 = v_muladd(v_kyk, v_add(vx_load(S0 + 2 * VTraits<v_float32>::vlanes()), vx_load(S1 + 2 * VTraits<v_float32>::vlanes())), s2);
  1668	                    s3 = v_muladd(v_kyk, v_add(vx_load(S0 + 3 * VTraits<v_float32>::vlanes()), vx_load(S1 + 3 * VTraits<v_float32>::vlanes())), s3);
  1669	                }
  1670	                v_store(_dst + i, v_pack_u(v_pack(v_round(s0), v_round(s1)), v_pack(v_round(s2), v_round(s3))));
  1671	            }
  1672	        }
  1673	        else
  1674	        {
  1675	            for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes() )
  1676	            {
  1677	                v_float32 s0 = vx_setall_f32(delta);
  1678	                v_float32 s1 = vx_setall_f32(delta);
  1679	                v_float32 s2 = vx_setall_f32(delta);
  1680	                v_float32 s3 = vx_setall_f32(delta);
  1681	                for( k = 1; k <= ksize2; k++ )
  1682	                {
  1683	                    v_float32 v_kyk = vx_setall_f32(ky[k]);
  1684	                    const float* S0 = src[k] + i;
  1685	                    const float* S1 = src[-k] + i;
  1686	                    s0 = v_muladd(v_kyk, v_sub(vx_load(S0), vx_load(S1)), s0);
  1687	                    s1 = v_muladd(v_kyk, v_sub(vx_load(S0 + VTraits<v_float32>::vlanes()), vx_load(S1 + VTraits<v_float32>::vlanes())), s1);
  1688	                    s2 = v_muladd(v_kyk, v_sub(vx_load(S0 + 2 * VTraits<v_float32>::vlanes()), vx_load(S1 + 2 * VTraits<v_float32>::vlanes())), s2);
  1689	                    s3 = v_muladd(v_kyk, v_sub(vx_load(S0 + 3 * VTraits<v_float32>::vlanes()), vx_load(S1 + 3 * VTraits<v_float32>::vlanes())), s3);
  1690	                }
  1691	                v_store(_dst + i, v_pack_u(v_pack(v_round(s0), v_round(s1)), v_pack(v_round(s2), v_round(s3))));
  1692	            }
  1693	        }
  1694	        return i;
  1695	    }
  1696	    int symmetryType;
  1697	    float delta;
  1698	    Mat kernel;
  1699	};
  1700	
  1701	struct SymmColumnVec_32s16s
  1702	{
  1703	    SymmColumnVec_32s16s() { symmetryType = 0; delta = 0; }
  1704	    SymmColumnVec_32s16s(const Mat& _kernel, int _symmetryType, int, double _delta)
  1705	    {
  1706	        symmetryType = _symmetryType;
  1707	        kernel = _kernel;
  1708	        delta = saturate_cast<int>(_delta);
  1709	        CV_Assert( (symmetryType & (KERNEL_SYMMETRICAL | KERNEL_ASYMMETRICAL)) != 0 );
  1710	    }
  1711	
  1712	    int operator()(const uchar** _src, uchar* _dst, int width) const
  1713	    {
  1714	        CV_INSTRUMENT_REGION();
  1715	
  1716	        int _ksize = kernel.rows + kernel.cols - 1;
  1717	        if( _ksize == 1 )
  1718	            return 0;
  1719	        int ksize2 = _ksize/2;
  1720	        const int* ky = kernel.ptr<int>() + ksize2;
  1721	        int i = 0, k;
  1722	        bool symmetrical = (symmetryType & KERNEL_SYMMETRICAL) != 0;
  1723	        const int** src = (const int**)_src;
  1724	        short* dst = (short*)_dst;
  1725	
  1726	        const int step = VTraits<v_int32>::vlanes();
  1727	        v_int32 d4 = vx_setall_s32(delta);
  1728	
  1729	        if( symmetrical )
  1730	        {
  1731	            v_int32 f0 = vx_setall_s32(ky[0]);
  1732	            for( ; i <= width - 2*VTraits<v_int16>::vlanes(); i += 2*VTraits<v_int16>::vlanes() )
  1733	            {
  1734	                const int* S = src[0] + i;
  1735	                v_int32 s0 = v_muladd(vx_load(S), f0, d4);
  1736	                v_int32 s1 = v_muladd(vx_load(S + step), f0, d4);
  1737	                v_int32 s2 = v_muladd(vx_load(S + 2*step), f0, d4);
  1738	                v_int32 s3 = v_muladd(vx_load(S + 3*step), f0, d4);
  1739	                for( k = 1; k <= ksize2; k++ )
  1740	                {
  1741	                    v_int32 f = vx_setall_s32(ky[k]);
  1742	                    const int* S0 = src[k] + i;
  1743	                    const int* S1 = src[-k] + i;
  1744	                    s0 = v_muladd(v_add(vx_load(S0), vx_load(S1)), f, s0);
  1745	                    s1 = v_muladd(v_add(vx_load(S0 + step), vx_load(S1 + step)), f, s1);
  1746	                    s2 = v_muladd(v_add(vx_load(S0 + 2*step), vx_load(S1 + 2*step)), f, s2);
  1747	                    s3 = v_muladd(v_add(vx_load(S0 + 3*step), vx_load(S1 + 3*step)), f, s3);
  1748	                }
  1749	                v_store(dst + i, v_pack(s0, s1));
  1750	                v_store(dst + i + VTraits<v_int16>::vlanes(), v_pack(s2, s3));
  1751	            }
  1752	        }
  1753	        else
  1754	        {
  1755	            for( ; i <= width - 2*VTraits<v_int16>::vlanes(); i += 2*VTraits<v_int16>::vlanes() )
  1756	            {
  1757	                v_int32 s0 = d4, s1 = d4, s2 = d4, s3 = d4;
  1758	                for( k = 1; k <= ksize2; k++ )
  1759	                {
  1760	                    v_int32 f = vx_setall_s32(ky[k]);
  1761	                    const int* S0 = src[k] + i;
  1762	                    const int* S1 = src[-k] + i;
  1763	                    s0 = v_muladd(v_sub(vx_load(S0), vx_load(S1)), f, s0);
  1764	                    s1 = v_muladd(v_sub(vx_load(S0 + step), vx_load(S1 + step)), f, s1);
  1765	                    s2 = v_muladd(v_sub(vx_load(S0 + 2*step), vx_load(S1 + 2*step)), f, s2);
  1766	                    s3 = v_muladd(v_sub(vx_load(S0 + 3*step), vx_load(S1 + 3*step)), f, s3);
  1767	                }
  1768	                v_store(dst + i, v_pack(s0, s1));
  1769	                v_store(dst + i + VTraits<v_int16>::vlanes(), v_pack(s2, s3));
  1770	            }
  1771	        }
  1772	        return i;
  1773	    }
  1774	
  1775	    int symmetryType;
  1776	    int delta;
  1777	    Mat kernel;
  1778	};
  1779	
  1780	
  1781	struct SymmColumnSmallVec_32s16s
  1782	{
  1783	    SymmColumnSmallVec_32s16s() { symmetryType=0; delta = 0; }
  1784	    SymmColumnSmallVec_32s16s(const Mat& _kernel, int _symmetryType, int _bits, double _delta)
  1785	    {
  1786	        symmetryType = _symmetryType;
  1787	        _kernel.convertTo(kernel, CV_32F, 1./(1 << _bits), 0);
  1788	        delta = (float)(_delta/(1 << _bits));
  1789	        CV_Assert( (symmetryType & (KERNEL_SYMMETRICAL | KERNEL_ASYMMETRICAL)) != 0 );
  1790	    }
  1791	
  1792	    int operator()(const uchar** _src, uchar* _dst, int width) const
  1793	    {
  1794	        CV_INSTRUMENT_REGION();
  1795	
  1796	        int ksize2 = (kernel.rows + kernel.cols - 1)/2;
  1797	        const float* ky = kernel.ptr<float>() + ksize2;
  1798	        int i = 0;
  1799	        bool symmetrical = (symmetryType & KERNEL_SYMMETRICAL) != 0;
  1800	        const int** src = (const int**)_src;
  1801	        const int *S0 = src[-1], *S1 = src[0], *S2 = src[1];
  1802	        short* dst = (short*)_dst;
  1803	
  1804	        v_float32 df4 = vx_setall_f32(delta);
  1805	        int d = cvRound(delta);
  1806	        v_int16 d8 = vx_setall_s16((short)d);
  1807	        if( symmetrical )
  1808	        {
  1809	            if( ky[0] == 2 && ky[1] == 1 )
  1810	            {
  1811	                for( ; i <= width - 2*VTraits<v_int16>::vlanes(); i += 2*VTraits<v_int16>::vlanes() )
  1812	                {
  1813	                    v_int32 s0 = vx_load(S1 + i);
  1814	                    v_int32 s1 = vx_load(S1 + i + VTraits<v_int32>::vlanes());
  1815	                    v_int32 s2 = vx_load(S1 + i + 2*VTraits<v_int32>::vlanes());
  1816	                    v_int32 s3 = vx_load(S1 + i + 3*VTraits<v_int32>::vlanes());
  1817	                    v_store(dst + i, v_add(v_pack(v_add(v_add(vx_load(S0 + i), vx_load(S2 + i)), v_add(s0, s0)), v_add(v_add(vx_load(S0 + i + VTraits<v_int32>::vlanes()), vx_load(S2 + i + VTraits<v_int32>::vlanes())), v_add(s1, s1))), d8));
  1818	                    v_store(dst + i + VTraits<v_int16>::vlanes(), v_add(v_pack(v_add(v_add(vx_load(S0 + i + 2 * VTraits<v_int32>::vlanes()), vx_load(S2 + i + 2 * VTraits<v_int32>::vlanes())), v_add(s2, s2)), v_add(v_add(vx_load(S0 + i + 3 * VTraits<v_int32>::vlanes()), vx_load(S2 + i + 3 * VTraits<v_int32>::vlanes())), v_add(s3, s3))), d8));
  1819	                }
  1820	                if( i <= width - VTraits<v_int16>::vlanes() )
  1821	                {
  1822	                    v_int32 sl = vx_load(S1 + i);
  1823	                    v_int32 sh = vx_load(S1 + i + VTraits<v_int32>::vlanes());
  1824	                    v_store(dst + i, v_add(v_pack(v_add(v_add(vx_load(S0 + i), vx_load(S2 + i)), v_add(sl, sl)), v_add(v_add(vx_load(S0 + i + VTraits<v_int32>::vlanes()), vx_load(S2 + i + VTraits<v_int32>::vlanes())), v_add(sh, sh))), d8));
  1825	                    i += VTraits<v_int16>::vlanes();
  1826	                }
  1827	                if( i <= width - VTraits<v_int32>::vlanes() )
  1828	                {
  1829	                    v_int32 s = vx_load(S1 + i);
  1830	                    v_pack_store(dst + i, v_add(v_add(v_add(vx_load(S0 + i), vx_load(S2 + i)), vx_setall_s32(d)), v_add(s, s)));
  1831	                    i += VTraits<v_int32>::vlanes();
  1832	                }
  1833	            }
  1834	            else if( ky[0] == -2 && ky[1] == 1 )
  1835	            {
  1836	                for( ; i <= width - 2*VTraits<v_int16>::vlanes(); i += 2*VTraits<v_int16>::vlanes() )
  1837	                {
  1838	                    v_int32 s0 = vx_load(S1 + i);
  1839	                    v_int32 s1 = vx_load(S1 + i + VTraits<v_int32>::vlanes());
  1840	                    v_int32 s2 = vx_load(S1 + i + 2*VTraits<v_int32>::vlanes());
  1841	                    v_int32 s3 = vx_load(S1 + i + 3*VTraits<v_int32>::vlanes());
  1842	                    v_store(dst + i, v_add(v_pack(v_sub(v_add(vx_load(S0 + i), vx_load(S2 + i)), v_add(s0, s0)), v_sub(v_add(vx_load(S0 + i + VTraits<v_int32>::vlanes()), vx_load(S2 + i + VTraits<v_int32>::vlanes())), v_add(s1, s1))), d8));
  1843	                    v_store(dst + i + VTraits<v_int16>::vlanes(), v_add(v_pack(v_sub(v_add(vx_load(S0 + i + 2 * VTraits<v_int32>::vlanes()), vx_load(S2 + i + 2 * VTraits<v_int32>::vlanes())), v_add(s2, s2)), v_sub(v_add(vx_load(S0 + i + 3 * VTraits<v_int32>::vlanes()), vx_load(S2 + i + 3 * VTraits<v_int32>::vlanes())), v_add(s3, s3))), d8));
  1844	                }
  1845	                if( i <= width - VTraits<v_int16>::vlanes() )
  1846	                {
  1847	                    v_int32 sl = vx_load(S1 + i);
  1848	                    v_int32 sh = vx_load(S1 + i + VTraits<v_int32>::vlanes());
  1849	                    v_store(dst + i, v_add(v_pack(v_sub(v_add(vx_load(S0 + i), vx_load(S2 + i)), v_add(sl, sl)), v_sub(v_add(vx_load(S0 + i + VTraits<v_int32>::vlanes()), vx_load(S2 + i + VTraits<v_int32>::vlanes())), v_add(sh, sh))), d8));
  1850	                    i += VTraits<v_int16>::vlanes();
  1851	                }
  1852	                if( i <= width - VTraits<v_int32>::vlanes() )
  1853	                {
  1854	                    v_int32 s = vx_load(S1 + i);
  1855	                    v_pack_store(dst + i, v_sub(v_add(v_add(vx_load(S0 + i), vx_load(S2 + i)), vx_setall_s32(d)), v_add(s, s)));
  1856	                    i += VTraits<v_int32>::vlanes();
  1857	                }
  1858	            }
  1859	#if CV_NEON
  1860	            else if( ky[0] == (float)((int)ky[0]) && ky[1] == (float)((int)ky[1]) )
  1861	            {
  1862	                v_int32 k0 = vx_setall_s32((int)ky[0]), k1 = vx_setall_s32((int)ky[1]);
  1863	                v_int32 d4 = vx_setall_s32(d);
  1864	                for( ; i <= width - 2*VTraits<v_int16>::vlanes(); i += 2*VTraits<v_int16>::vlanes() )
  1865	                {
  1866	                    v_store(dst + i, v_pack(v_muladd(v_add(vx_load(S0 + i), vx_load(S2 + i)), k1, v_muladd(vx_load(S1 + i), k0, d4)),
  1867	                                            v_muladd(v_add(vx_load(S0 + i + VTraits<v_int32>::vlanes()), vx_load(S2 + i + VTraits<v_int32>::vlanes())), k1, v_muladd(vx_load(S1 + i + VTraits<v_int32>::vlanes()), k0, d4))));
  1868	                    v_store(dst + i + VTraits<v_int16>::vlanes(), v_pack(v_muladd(v_add(vx_load(S0 + i + 2 * VTraits<v_int32>::vlanes()), vx_load(S2 + i + 2 * VTraits<v_int32>::vlanes())), k1, v_muladd(vx_load(S1 + i + 2*VTraits<v_int32>::vlanes()), k0, d4)),
  1869	                                                              v_muladd(v_add(vx_load(S0 + i + 3 * VTraits<v_int32>::vlanes()), vx_load(S2 + i + 3 * VTraits<v_int32>::vlanes())), k1, v_muladd(vx_load(S1 + i + 3*VTraits<v_int32>::vlanes()), k0, d4))));
  1870	                }
  1871	                if( i <= width - VTraits<v_int16>::vlanes() )
  1872	                {
  1873	                    v_store(dst + i, v_pack(v_muladd(v_add(vx_load(S0 + i), vx_load(S2 + i)), k1, v_muladd(vx_load(S1 + i), k0, d4)),
  1874	                                            v_muladd(v_add(vx_load(S0 + i + VTraits<v_int32>::vlanes()), vx_load(S2 + i + VTraits<v_int32>::vlanes())), k1, v_muladd(vx_load(S1 + i + VTraits<v_int32>::vlanes()), k0, d4))));
  1875	                    i += VTraits<v_int16>::vlanes();
  1876	                }
  1877	                if( i <= width - VTraits<v_int32>::vlanes() )
  1878	                {
  1879	                    v_pack_store(dst + i, v_muladd(v_add(vx_load(S0 + i), vx_load(S2 + i)), k1, v_muladd(vx_load(S1 + i), k0, d4)));
  1880	                    i += VTraits<v_int32>::vlanes();
  1881	                }
  1882	            }
  1883	#endif
  1884	            else
  1885	            {
  1886	                v_float32 k0 = vx_setall_f32(ky[0]), k1 = vx_setall_f32(ky[1]);
  1887	                for( ; i <= width - 2*VTraits<v_int16>::vlanes(); i += 2*VTraits<v_int16>::vlanes() )
  1888	                {
  1889	                    v_store(dst + i, v_pack(v_round(v_muladd(v_cvt_f32(v_add(vx_load(S0 + i), vx_load(S2 + i))), k1, v_muladd(v_cvt_f32(vx_load(S1 + i)), k0, df4))),
  1890	                                            v_round(v_muladd(v_cvt_f32(v_add(vx_load(S0 + i + VTraits<v_int32>::vlanes()), vx_load(S2 + i + VTraits<v_int32>::vlanes()))), k1, v_muladd(v_cvt_f32(vx_load(S1 + i + VTraits<v_int32>::vlanes())), k0, df4)))));
  1891	                    v_store(dst + i + VTraits<v_int16>::vlanes(), v_pack(v_round(v_muladd(v_cvt_f32(v_add(vx_load(S0 + i + 2 * VTraits<v_int32>::vlanes()), vx_load(S2 + i + 2 * VTraits<v_int32>::vlanes()))), k1, v_muladd(v_cvt_f32(vx_load(S1 + i + 2*VTraits<v_int32>::vlanes())), k0, df4))),
  1892	                                                              v_round(v_muladd(v_cvt_f32(v_add(vx_load(S0 + i + 3 * VTraits<v_int32>::vlanes()), vx_load(S2 + i + 3 * VTraits<v_int32>::vlanes()))), k1, v_muladd(v_cvt_f32(vx_load(S1 + i + 3*VTraits<v_int32>::vlanes())), k0, df4)))));
  1893	                }
  1894	                if( i <= width - VTraits<v_int16>::vlanes() )
  1895	                {
  1896	                    v_store(dst + i, v_pack(v_round(v_muladd(v_cvt_f32(v_add(vx_load(S0 + i), vx_load(S2 + i))), k1, v_muladd(v_cvt_f32(vx_load(S1 + i)), k0, df4))),
  1897	                                            v_round(v_muladd(v_cvt_f32(v_add(vx_load(S0 + i + VTraits<v_int32>::vlanes()), vx_load(S2 + i + VTraits<v_int32>::vlanes()))), k1, v_muladd(v_cvt_f32(vx_load(S1 + i + VTraits<v_int32>::vlanes())), k0, df4)))));
  1898	                    i += VTraits<v_int16>::vlanes();
  1899	                }
  1900	                if( i <= width - VTraits<v_int32>::vlanes() )
  1901	                {
  1902	                    v_pack_store(dst + i, v_round(v_muladd(v_cvt_f32(v_add(vx_load(S0 + i), vx_load(S2 + i))), k1, v_muladd(v_cvt_f32(vx_load(S1 + i)), k0, df4))));
  1903	                    i += VTraits<v_int32>::vlanes();
  1904	                }
  1905	            }
  1906	        }
  1907	        else
  1908	        {
  1909	            if( fabs(ky[1]) == 1 && ky[1] == -ky[-1] )
  1910	            {
  1911	                if( ky[1] < 0 )
  1912	                    std::swap(S0, S2);
  1913	                for( ; i <= width - 2*VTraits<v_int16>::vlanes(); i += 2*VTraits<v_int16>::vlanes() )
  1914	                {
  1915	                    v_store(dst + i, v_add(v_pack(v_sub(vx_load(S2 + i), vx_load(S0 + i)), v_sub(vx_load(S2 + i + VTraits<v_int32>::vlanes()), vx_load(S0 + i + VTraits<v_int32>::vlanes()))), d8));
  1916	                    v_store(dst + i + VTraits<v_int16>::vlanes(), v_add(v_pack(v_sub(vx_load(S2 + i + 2 * VTraits<v_int32>::vlanes()), vx_load(S0 + i + 2 * VTraits<v_int32>::vlanes())), v_sub(vx_load(S2 + i + 3 * VTraits<v_int32>::vlanes()), vx_load(S0 + i + 3 * VTraits<v_int32>::vlanes()))), d8));
  1917	                }
  1918	                if( i <= width - VTraits<v_int16>::vlanes() )
  1919	                {
  1920	                    v_store(dst + i, v_add(v_pack(v_sub(vx_load(S2 + i), vx_load(S0 + i)), v_sub(vx_load(S2 + i + VTraits<v_int32>::vlanes()), vx_load(S0 + i + VTraits<v_int32>::vlanes()))), d8));
  1921	                    i += VTraits<v_int16>::vlanes();
  1922	                }
  1923	                if( i <= width - VTraits<v_int32>::vlanes() )
  1924	                {
  1925	                    v_pack_store(dst + i, v_add(v_sub(vx_load(S2 + i), vx_load(S0 + i)), vx_setall_s32(d)));
  1926	                    i += VTraits<v_int32>::vlanes();
  1927	                }
  1928	            }
  1929	            else
  1930	            {
  1931	                v_float32 k1 = vx_setall_f32(ky[1]);
  1932	                for( ; i <= width - 2*VTraits<v_int16>::vlanes(); i += 2*VTraits<v_int16>::vlanes() )
  1933	                {
  1934	                    v_store(dst + i, v_pack(v_round(v_muladd(v_cvt_f32(v_sub(vx_load(S2 + i), vx_load(S0 + i))), k1, df4)),
  1935	                                            v_round(v_muladd(v_cvt_f32(v_sub(vx_load(S2 + i + VTraits<v_int32>::vlanes()), vx_load(S0 + i + VTraits<v_int32>::vlanes()))), k1, df4))));
  1936	                    v_store(dst + i + VTraits<v_int16>::vlanes(), v_pack(v_round(v_muladd(v_cvt_f32(v_sub(vx_load(S2 + i + 2 * VTraits<v_int32>::vlanes()), vx_load(S0 + i + 2 * VTraits<v_int32>::vlanes()))), k1, df4)),
  1937	                                                              v_round(v_muladd(v_cvt_f32(v_sub(vx_load(S2 + i + 3 * VTraits<v_int32>::vlanes()), vx_load(S0 + i + 3 * VTraits<v_int32>::vlanes()))), k1, df4))));
  1938	                }
  1939	                if( i <= width - VTraits<v_int16>::vlanes() )
  1940	                {
  1941	                    v_store(dst + i, v_pack(v_round(v_muladd(v_cvt_f32(v_sub(vx_load(S2 + i), vx_load(S0 + i))), k1, df4)),
  1942	                                            v_round(v_muladd(v_cvt_f32(v_sub(vx_load(S2 + i + VTraits<v_int32>::vlanes()), vx_load(S0 + i + VTraits<v_int32>::vlanes()))), k1, df4))));
  1943	                    i += VTraits<v_int16>::vlanes();
  1944	                }
  1945	                if( i <= width - VTraits<v_int32>::vlanes() )
  1946	                {
  1947	                    v_pack_store(dst + i, v_round(v_muladd(v_cvt_f32(v_sub(vx_load(S2 + i), vx_load(S0 + i))), k1, df4)));
  1948	                    i += VTraits<v_int32>::vlanes();
  1949	                }
  1950	            }
  1951	        }
  1952	        return i;
  1953	    }
  1954	
  1955	    int symmetryType;
  1956	    float delta;
  1957	    Mat kernel;
  1958	};
  1959	
  1960	
  1961	/////////////////////////////////////// 16s //////////////////////////////////
  1962	
  1963	struct RowVec_16s32f
  1964	{
  1965	    RowVec_16s32f() {}
  1966	    RowVec_16s32f( const Mat& _kernel )
  1967	    {
  1968	        kernel = _kernel;
  1969	    }
  1970	
  1971	    int operator()(const uchar* _src, uchar* _dst, int width, int cn) const
  1972	    {
  1973	        CV_INSTRUMENT_REGION();
  1974	
  1975	        int i = 0, k, _ksize = kernel.rows + kernel.cols - 1;
  1976	        float* dst = (float*)_dst;
  1977	        const float* _kx = kernel.ptr<float>();
  1978	        width *= cn;
  1979	
  1980	        for( ; i <= width - 2*VTraits<v_int16>::vlanes(); i += 2*VTraits<v_int16>::vlanes() )
  1981	        {
  1982	            const short* src = (const short*)_src + i;
  1983	            v_float32 s0 = vx_setzero_f32();
  1984	            v_float32 s1 = vx_setzero_f32();
  1985	            v_float32 s2 = vx_setzero_f32();
  1986	            v_float32 s3 = vx_setzero_f32();
  1987	            for( k = 0; k < _ksize; k++, src += cn )
  1988	            {
  1989	                v_float32 f = vx_setall_f32(_kx[k]);
  1990	                v_int16 xl = vx_load(src);
  1991	                v_int16 xh = vx_load(src + VTraits<v_int16>::vlanes());
  1992	                s0 = v_muladd(v_cvt_f32(v_expand_low(xl)), f, s0);
  1993	                s1 = v_muladd(v_cvt_f32(v_expand_high(xl)), f, s1);
  1994	                s2 = v_muladd(v_cvt_f32(v_expand_low(xh)), f, s2);
  1995	                s3 = v_muladd(v_cvt_f32(v_expand_high(xh)), f, s3);
  1996	            }
  1997	            v_store(dst + i, s0);
  1998	            v_store(dst + i + VTraits<v_float32>::vlanes(), s1);
  1999	            v_store(dst + i + 2*VTraits<v_float32>::vlanes(), s2);
  2000	            v_store(dst + i + 3*VTraits<v_float32>::vlanes(), s3);
  2001	        }
  2002	        if( i <= width - VTraits<v_int16>::vlanes() )
  2003	        {
  2004	            const short* src = (const short*)_src + i;
  2005	            v_float32 s0 = vx_setzero_f32();
  2006	            v_float32 s1 = vx_setzero_f32();
  2007	            for( k = 0; k < _ksize; k++, src += cn )
  2008	            {
  2009	                v_float32 f = vx_setall_f32(_kx[k]);
  2010	                v_int16 x = vx_load(src);
  2011	                s0 = v_muladd(v_cvt_f32(v_expand_low(x)), f, s0);
  2012	                s1 = v_muladd(v_cvt_f32(v_expand_high(x)), f, s1);
  2013	            }
  2014	            v_store(dst + i, s0);
  2015	            v_store(dst + i + VTraits<v_float32>::vlanes(), s1);
  2016	            i += VTraits<v_int16>::vlanes();
  2017	        }
  2018	        if( i <= width - VTraits<v_float32>::vlanes() )
  2019	        {
  2020	            const short* src = (const short*)_src + i;
  2021	            v_float32 s0 = vx_setzero_f32();
  2022	            for( k = 0; k < _ksize; k++, src += cn )
  2023	                s0 = v_muladd(v_cvt_f32(vx_load_expand(src)), vx_setall_f32(_kx[k]), s0);
  2024	            v_store(dst + i, s0);
  2025	            i += VTraits<v_float32>::vlanes();
  2026	        }
  2027	        return i;
  2028	    }
  2029	
  2030	    Mat kernel;
  2031	};
  2032	
  2033	
  2034	struct SymmColumnVec_32f16s
  2035	{
  2036	    SymmColumnVec_32f16s() { symmetryType=0; delta = 0; }
  2037	    SymmColumnVec_32f16s(const Mat& _kernel, int _symmetryType, int, double _delta)
  2038	    {
  2039	        symmetryType = _symmetryType;
  2040	        kernel = _kernel;
  2041	        delta = (float)_delta;
  2042	        CV_Assert( (symmetryType & (KERNEL_SYMMETRICAL | KERNEL_ASYMMETRICAL)) != 0 );
  2043	    }
  2044	
  2045	    int operator()(const uchar** _src, uchar* _dst, int width) const
  2046	    {
  2047	        CV_INSTRUMENT_REGION();
  2048	
  2049	        int _ksize = kernel.rows + kernel.cols - 1;
  2050	        if( _ksize == 1 )
  2051	            return 0;
  2052	        int ksize2 = _ksize / 2;
  2053	        const float* ky = kernel.ptr<float>() + ksize2;
  2054	        int i = 0, k;
  2055	        bool symmetrical = (symmetryType & KERNEL_SYMMETRICAL) != 0;
  2056	        const float** src = (const float**)_src;
  2057	        short* dst = (short*)_dst;
  2058	
  2059	        v_float32 d4 = vx_setall_f32(delta);
  2060	        if( symmetrical )
  2061	        {
  2062	            v_float32 k0 = vx_setall_f32(ky[0]);
  2063	            v_float32 k1 = vx_setall_f32(ky[1]);
  2064	            for( ; i <= width - 2*VTraits<v_int16>::vlanes(); i += 2*VTraits<v_int16>::vlanes() )
  2065	            {
  2066	                v_float32 s0 = v_muladd(vx_load(src[0] + i), k0, d4);
  2067	                v_float32 s1 = v_muladd(vx_load(src[0] + i + VTraits<v_float32>::vlanes()), k0, d4);
  2068	                v_float32 s2 = v_muladd(vx_load(src[0] + i + 2*VTraits<v_float32>::vlanes()), k0, d4);
  2069	                v_float32 s3 = v_muladd(vx_load(src[0] + i + 3*VTraits<v_float32>::vlanes()), k0, d4);
  2070	                s0 = v_muladd(v_add(vx_load(src[1] + i), vx_load(src[-1] + i)), k1, s0);
  2071	                s1 = v_muladd(v_add(vx_load(src[1] + i + VTraits<v_float32>::vlanes()), vx_load(src[-1] + i + VTraits<v_float32>::vlanes())), k1, s1);
  2072	                s2 = v_muladd(v_add(vx_load(src[1] + i + 2 * VTraits<v_float32>::vlanes()), vx_load(src[-1] + i + 2 * VTraits<v_float32>::vlanes())), k1, s2);
  2073	                s3 = v_muladd(v_add(vx_load(src[1] + i + 3 * VTraits<v_float32>::vlanes()), vx_load(src[-1] + i + 3 * VTraits<v_float32>::vlanes())), k1, s3);
  2074	                for( k = 2; k <= ksize2; k++ )
  2075	                {
  2076	                    v_float32 k2 = vx_setall_f32(ky[k]);
  2077	                    s0 = v_muladd(v_add(vx_load(src[k] + i), vx_load(src[-k] + i)), k2, s0);
  2078	                    s1 = v_muladd(v_add(vx_load(src[k] + i + VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + VTraits<v_float32>::vlanes())), k2, s1);
  2079	                    s2 = v_muladd(v_add(vx_load(src[k] + i + 2 * VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + 2 * VTraits<v_float32>::vlanes())), k2, s2);
  2080	                    s3 = v_muladd(v_add(vx_load(src[k] + i + 3 * VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + 3 * VTraits<v_float32>::vlanes())), k2, s3);
  2081	                }
  2082	                v_store(dst + i, v_pack(v_round(s0), v_round(s1)));
  2083	                v_store(dst + i + VTraits<v_int16>::vlanes(), v_pack(v_round(s2), v_round(s3)));
  2084	            }
  2085	            if( i <= width - VTraits<v_int16>::vlanes() )
  2086	            {
  2087	                v_float32 s0 = v_muladd(vx_load(src[0] + i), k0, d4);
  2088	                v_float32 s1 = v_muladd(vx_load(src[0] + i + VTraits<v_float32>::vlanes()), k0, d4);
  2089	                s0 = v_muladd(v_add(vx_load(src[1] + i), vx_load(src[-1] + i)), k1, s0);
  2090	                s1 = v_muladd(v_add(vx_load(src[1] + i + VTraits<v_float32>::vlanes()), vx_load(src[-1] + i + VTraits<v_float32>::vlanes())), k1, s1);
  2091	                for( k = 2; k <= ksize2; k++ )
  2092	                {
  2093	                    v_float32 k2 = vx_setall_f32(ky[k]);
  2094	                    s0 = v_muladd(v_add(vx_load(src[k] + i), vx_load(src[-k] + i)), k2, s0);
  2095	                    s1 = v_muladd(v_add(vx_load(src[k] + i + VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + VTraits<v_float32>::vlanes())), k2, s1);
  2096	                }
  2097	                v_store(dst + i, v_pack(v_round(s0), v_round(s1)));
  2098	                i += VTraits<v_int16>::vlanes();
  2099	            }
  2100	            if( i <= width - VTraits<v_float32>::vlanes() )
  2101	            {
  2102	                v_float32 s0 = v_muladd(vx_load(src[0] + i), k0, d4);
  2103	                s0 = v_muladd(v_add(vx_load(src[1] + i), vx_load(src[-1] + i)), k1, s0);
  2104	                for( k = 2; k <= ksize2; k++ )
  2105	                    s0 = v_muladd(v_add(vx_load(src[k] + i), vx_load(src[-k] + i)), vx_setall_f32(ky[k]), s0);
  2106	                v_pack_store(dst + i, v_round(s0));
  2107	                i += VTraits<v_float32>::vlanes();
  2108	            }
  2109	        }
  2110	        else
  2111	        {
  2112	            v_float32 k1 = vx_setall_f32(ky[1]);
  2113	            for( ; i <= width - 2*VTraits<v_int16>::vlanes(); i += 2*VTraits<v_int16>::vlanes() )
  2114	            {
  2115	                v_float32 s0 = v_muladd(v_sub(vx_load(src[1] + i), vx_load(src[-1] + i)), k1, d4);
  2116	                v_float32 s1 = v_muladd(v_sub(vx_load(src[1] + i + VTraits<v_float32>::vlanes()), vx_load(src[-1] + i + VTraits<v_float32>::vlanes())), k1, d4);
  2117	                v_float32 s2 = v_muladd(v_sub(vx_load(src[1] + i + 2 * VTraits<v_float32>::vlanes()), vx_load(src[-1] + i + 2 * VTraits<v_float32>::vlanes())), k1, d4);
  2118	                v_float32 s3 = v_muladd(v_sub(vx_load(src[1] + i + 3 * VTraits<v_float32>::vlanes()), vx_load(src[-1] + i + 3 * VTraits<v_float32>::vlanes())), k1, d4);
  2119	                for( k = 2; k <= ksize2; k++ )
  2120	                {
  2121	                    v_float32 k2 = vx_setall_f32(ky[k]);
  2122	                    s0 = v_muladd(v_sub(vx_load(src[k] + i), vx_load(src[-k] + i)), k2, s0);
  2123	                    s1 = v_muladd(v_sub(vx_load(src[k] + i + VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + VTraits<v_float32>::vlanes())), k2, s1);
  2124	                    s2 = v_muladd(v_sub(vx_load(src[k] + i + 2 * VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + 2 * VTraits<v_float32>::vlanes())), k2, s2);
  2125	                    s3 = v_muladd(v_sub(vx_load(src[k] + i + 3 * VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + 3 * VTraits<v_float32>::vlanes())), k2, s3);
  2126	                }
  2127	                v_store(dst + i, v_pack(v_round(s0), v_round(s1)));
  2128	                v_store(dst + i + VTraits<v_int16>::vlanes(), v_pack(v_round(s2), v_round(s3)));
  2129	            }
  2130	            if( i <= width - VTraits<v_int16>::vlanes() )
  2131	            {
  2132	                v_float32 s0 = v_muladd(v_sub(vx_load(src[1] + i), vx_load(src[-1] + i)), k1, d4);
  2133	                v_float32 s1 = v_muladd(v_sub(vx_load(src[1] + i + VTraits<v_float32>::vlanes()), vx_load(src[-1] + i + VTraits<v_float32>::vlanes())), k1, d4);
  2134	                for( k = 2; k <= ksize2; k++ )
  2135	                {
  2136	                    v_float32 k2 = vx_setall_f32(ky[k]);
  2137	                    s0 = v_muladd(v_sub(vx_load(src[k] + i), vx_load(src[-k] + i)), k2, s0);
  2138	                    s1 = v_muladd(v_sub(vx_load(src[k] + i + VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + VTraits<v_float32>::vlanes())), k2, s1);
  2139	                }
  2140	                v_store(dst + i, v_pack(v_round(s0), v_round(s1)));
  2141	                i += VTraits<v_int16>::vlanes();
  2142	            }
  2143	            if( i <= width - VTraits<v_float32>::vlanes() )
  2144	            {
  2145	                v_float32 s0 = v_muladd(v_sub(vx_load(src[1] + i), vx_load(src[-1] + i)), k1, d4);
  2146	                for( k = 2; k <= ksize2; k++ )
  2147	                    s0 = v_muladd(v_sub(vx_load(src[k] + i), vx_load(src[-k] + i)), vx_setall_f32(ky[k]), s0);
  2148	                v_pack_store(dst + i, v_round(s0));
  2149	                i += VTraits<v_float32>::vlanes();
  2150	            }
  2151	        }
  2152	
  2153	        return i;
  2154	    }
  2155	
  2156	    int symmetryType;
  2157	    float delta;
  2158	    Mat kernel;
  2159	};
  2160	
  2161	
  2162	/////////////////////////////////////// 32f //////////////////////////////////
  2163	
  2164	struct RowVec_32f
  2165	{
  2166	    RowVec_32f()
  2167	    {
  2168	#if defined USE_IPP_SEP_FILTERS
  2169	        bufsz = -1;
  2170	#endif
  2171	    }
  2172	
  2173	    RowVec_32f( const Mat& _kernel )
  2174	    {
  2175	        kernel = _kernel;
  2176	#if defined USE_IPP_SEP_FILTERS
  2177	        bufsz = -1;
  2178	#endif
  2179	    }
  2180	
  2181	    int operator()(const uchar* _src, uchar* _dst, int width, int cn) const
  2182	    {
  2183	        CV_INSTRUMENT_REGION();
  2184	
  2185	#if defined USE_IPP_SEP_FILTERS
  2186	        CV_IPP_CHECK()
  2187	        {
  2188	            int ret = ippiOperator(_src, _dst, width, cn);
  2189	            if (ret > 0)
  2190	                return ret;
  2191	        }
  2192	#endif
  2193	        int _ksize = kernel.rows + kernel.cols - 1;
  2194	        CV_DbgAssert(_ksize > 0);
  2195	        const float* src0 = (const float*)_src;
  2196	        float* dst = (float*)_dst;
  2197	        const float* _kx = kernel.ptr<float>();
  2198	
  2199	        int i = 0, k;
  2200	        width *= cn;
  2201	
  2202	#if CV_AVX
  2203	        for (; i <= width - 8; i += 8)
  2204	        {
  2205	            const float* src = src0 + i;
  2206	            __m256 f, x0;
  2207	            __m256 s0 = _mm256_set1_ps(0.0f);
  2208	            for (k = 0; k < _ksize; k++, src += cn)
  2209	            {
  2210	                f = _mm256_set1_ps(_kx[k]);
  2211	                x0 = _mm256_loadu_ps(src);
  2212	#if CV_FMA3
  2213	                s0 = _mm256_fmadd_ps(x0, f, s0);
  2214	#else
  2215	                s0 = _mm256_add_ps(s0, _mm256_mul_ps(x0, f));
  2216	#endif
  2217	            }
  2218	            _mm256_storeu_ps(dst + i, s0);
  2219	        }
  2220	#endif
  2221	        v_float32 k0 = vx_setall_f32(_kx[0]);
  2222	        for( ; i <= width - 4*VTraits<v_float32>::vlanes(); i += 4*VTraits<v_float32>::vlanes() )
  2223	        {
  2224	            const float* src = src0 + i;
  2225	            v_float32 s0 = v_mul(vx_load(src), k0);
  2226	            v_float32 s1 = v_mul(vx_load(src + VTraits<v_float32>::vlanes()), k0);
  2227	            v_float32 s2 = v_mul(vx_load(src + 2 * VTraits<v_float32>::vlanes()), k0);
  2228	            v_float32 s3 = v_mul(vx_load(src + 3 * VTraits<v_float32>::vlanes()), k0);
  2229	            src += cn;
  2230	            for( k = 1; k < _ksize; k++, src += cn )
  2231	            {
  2232	                v_float32 k1 = vx_setall_f32(_kx[k]);
  2233	                s0 = v_muladd(vx_load(src), k1, s0);
  2234	                s1 = v_muladd(vx_load(src + VTraits<v_float32>::vlanes()), k1, s1);
  2235	                s2 = v_muladd(vx_load(src + 2*VTraits<v_float32>::vlanes()), k1, s2);
  2236	                s3 = v_muladd(vx_load(src + 3*VTraits<v_float32>::vlanes()), k1, s3);
  2237	            }
  2238	            v_store(dst + i, s0);
  2239	            v_store(dst + i + VTraits<v_float32>::vlanes(), s1);
  2240	            v_store(dst + i + 2*VTraits<v_float32>::vlanes(), s2);
  2241	            v_store(dst + i + 3*VTraits<v_float32>::vlanes(), s3);
  2242	        }
  2243	        if( i <= width - 2*VTraits<v_float32>::vlanes() )
  2244	        {
  2245	            const float* src = src0 + i;
  2246	            v_float32 s0 = v_mul(vx_load(src), k0);
  2247	            v_float32 s1 = v_mul(vx_load(src + VTraits<v_float32>::vlanes()), k0);
  2248	            src += cn;
  2249	            for( k = 1; k < _ksize; k++, src += cn )
  2250	            {
  2251	                v_float32 k1 = vx_setall_f32(_kx[k]);
  2252	                s0 = v_muladd(vx_load(src), k1, s0);
  2253	                s1 = v_muladd(vx_load(src + VTraits<v_float32>::vlanes()), k1, s1);
  2254	            }
  2255	            v_store(dst + i, s0);
  2256	            v_store(dst + i + VTraits<v_float32>::vlanes(), s1);
  2257	            i += 2*VTraits<v_float32>::vlanes();
  2258	        }
  2259	        if( i <= width - VTraits<v_float32>::vlanes() )
  2260	        {
  2261	            const float* src = src0 + i;
  2262	            v_float32 s0 = v_mul(vx_load(src), k0);
  2263	            src += cn;
  2264	            for( k = 1; k < _ksize; k++, src += cn )
  2265	                s0 = v_muladd(vx_load(src), vx_setall_f32(_kx[k]), s0);
  2266	            v_store(dst + i, s0);
  2267	            i += VTraits<v_float32>::vlanes();
  2268	        }
  2269	        return i;
  2270	    }
  2271	
  2272	    Mat kernel;
  2273	#if defined USE_IPP_SEP_FILTERS
  2274	private:
  2275	    mutable int bufsz;
  2276	    int ippiOperator(const uchar* _src, uchar* _dst, int width, int cn) const
  2277	    {
  2278	        CV_INSTRUMENT_REGION_IPP();
  2279	
  2280	        int _ksize = kernel.rows + kernel.cols - 1;
  2281	        if ((1 != cn && 3 != cn) || width < _ksize*8)
  2282	            return 0;
  2283	
  2284	        const float* src = (const float*)_src;
  2285	        float* dst = (float*)_dst;
  2286	        const float* _kx = (const float*)kernel.data;
  2287	
  2288	        IppiSize roisz = { width, 1 };
  2289	        if( bufsz < 0 )
  2290	        {
  2291	            if( (cn == 1 && ippiFilterRowBorderPipelineGetBufferSize_32f_C1R(roisz, _ksize, &bufsz) < 0) ||
  2292	                (cn == 3 && ippiFilterRowBorderPipelineGetBufferSize_32f_C3R(roisz, _ksize, &bufsz) < 0))
  2293	                return 0;
  2294	        }
  2295	        AutoBuffer<uchar> buf(bufsz + 64);
  2296	        uchar* bufptr = alignPtr(buf.data(), 32);
  2297	        int step = (int)(width*sizeof(dst[0])*cn);
  2298	        float borderValue[] = {0.f, 0.f, 0.f};
  2299	        // here is the trick. IPP needs border type and extrapolates the row. We did it already.
  2300	        // So we pass anchor=0 and ignore the right tail of results since they are incorrect there.
  2301	        if( (cn == 1 && CV_INSTRUMENT_FUN_IPP(ippiFilterRowBorderPipeline_32f_C1R, src, step, &dst, roisz, _kx, _ksize, 0,
  2302	                                                            ippBorderRepl, borderValue[0], bufptr) < 0) ||
  2303	            (cn == 3 && CV_INSTRUMENT_FUN_IPP(ippiFilterRowBorderPipeline_32f_C3R, src, step, &dst, roisz, _kx, _ksize, 0,
  2304	                                                            ippBorderRepl, borderValue, bufptr) < 0))
  2305	        {
  2306	            setIppErrorStatus();
  2307	            return 0;
  2308	        }
  2309	        CV_IMPL_ADD(CV_IMPL_IPP);
  2310	        return width - _ksize + 1;
  2311	    }
  2312	#endif
  2313	};
  2314	
  2315	
  2316	struct SymmRowSmallVec_32f
  2317	{
  2318	    SymmRowSmallVec_32f() { symmetryType = 0; }
  2319	    SymmRowSmallVec_32f( const Mat& _kernel, int _symmetryType )
  2320	    {
  2321	        kernel = _kernel;
  2322	        symmetryType = _symmetryType;
  2323	    }
  2324	
  2325	    int operator()(const uchar* _src, uchar* _dst, int width, int cn) const
  2326	    {
  2327	        CV_INSTRUMENT_REGION();
  2328	
  2329	        int i = 0, _ksize = kernel.rows + kernel.cols - 1;
  2330	        if( _ksize == 1 )
  2331	            return 0;
  2332	        float* dst = (float*)_dst;
  2333	        const float* src = (const float*)_src + (_ksize/2)*cn;
  2334	        bool symmetrical = (symmetryType & KERNEL_SYMMETRICAL) != 0;
  2335	        const float* kx = kernel.ptr<float>() + _ksize/2;
  2336	        width *= cn;
  2337	
  2338	        if( symmetrical )
  2339	        {
  2340	            if( _ksize == 3 )
  2341	            {
  2342	                if( fabs(kx[0]) == 2 && kx[1] == 1 )
  2343	                {
  2344	#if CV_FMA3 || CV_AVX2
  2345	                    v_float32 k0 = vx_setall_f32(kx[0]);
  2346	                    for( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes(), src += VTraits<v_float32>::vlanes() )
  2347	                        v_store(dst + i, v_muladd(vx_load(src), k0, v_add(vx_load(src - cn), vx_load(src + cn))));
  2348	#else
  2349	                    if( kx[0] > 0 )
  2350	                        for( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes(), src += VTraits<v_float32>::vlanes() )
  2351	                        {
  2352	                            v_float32 x = vx_load(src);
  2353	                            v_store(dst + i, v_add(vx_load(src - cn), vx_load(src + cn), x , x));
  2354	                        }
  2355	                    else
  2356	                        for( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes(), src += VTraits<v_float32>::vlanes() )
  2357	                        {
  2358	                            v_float32 x = vx_load(src);
  2359	                            v_store(dst + i, v_sub(v_add(vx_load(src - cn), vx_load(src + cn)), v_add(x, x)));
  2360	                        }
  2361	#endif
  2362	                }
  2363	                else
  2364	                {
  2365	                    v_float32 k0 = vx_setall_f32(kx[0]), k1 = vx_setall_f32(kx[1]);
  2366	                    for( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes(), src += VTraits<v_float32>::vlanes() )
  2367	                        v_store(dst + i, v_muladd(vx_load(src), k0, v_mul(v_add(vx_load(src - cn), vx_load(src + cn)), k1)));
  2368	                }
  2369	            }
  2370	            else if( _ksize == 5 )
  2371	            {
  2372	                if( kx[0] == -2 && kx[1] == 0 && kx[2] == 1 )
  2373	                {
  2374	#if CV_FMA3 || CV_AVX2
  2375	                    v_float32 k0 = vx_setall_f32(-2);
  2376	                    for( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes(), src += VTraits<v_float32>::vlanes() )
  2377	                        v_store(dst + i, v_muladd(vx_load(src), k0, v_add(vx_load(src - 2 * cn), vx_load(src + 2 * cn))));
  2378	#else
  2379	                    for( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes(), src += VTraits<v_float32>::vlanes() )
  2380	                    {
  2381	                        v_float32 x = vx_load(src);
  2382	                        v_store(dst + i, v_sub(v_add(vx_load(src - 2*cn), vx_load(src + 2*cn)), v_add(x, x)));
  2383	                    }
  2384	#endif
  2385	                }
  2386	                else
  2387	                {
  2388	                    v_float32 k0 = vx_setall_f32(kx[0]), k1 = vx_setall_f32(kx[1]), k2 = vx_setall_f32(kx[2]);
  2389	                    for( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes(), src += VTraits<v_float32>::vlanes() )
  2390	                        v_store(dst + i, v_muladd(v_add(vx_load(src + 2 * cn), vx_load(src - 2 * cn)), k2, v_muladd(vx_load(src), k0, v_mul(v_add(vx_load(src - cn), vx_load(src + cn)), k1))));
  2391	                }
  2392	            }
  2393	        }
  2394	        else
  2395	        {
  2396	            if( _ksize == 3 )
  2397	            {
  2398	                if( kx[0] == 0 && kx[1] == 1 )
  2399	                    for( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes(), src += VTraits<v_float32>::vlanes() )
  2400	                        v_store(dst + i, v_sub(vx_load(src + cn), vx_load(src - cn)));
  2401	                else
  2402	                {
  2403	                    v_float32 k1 = vx_setall_f32(kx[1]);
  2404	                    for( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes(), src += VTraits<v_float32>::vlanes() )
  2405	                        v_store(dst + i, v_mul(v_sub(vx_load(src + cn), vx_load(src - cn)), k1));
  2406	                }
  2407	            }
  2408	            else if( _ksize == 5 )
  2409	            {
  2410	                v_float32 k1 = vx_setall_f32(kx[1]), k2 = vx_setall_f32(kx[2]);
  2411	                for ( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes(), src += VTraits<v_float32>::vlanes() )
  2412	                    v_store(dst + i, v_muladd(v_sub(vx_load(src + 2 * cn), vx_load(src - 2 * cn)), k2, v_mul(v_sub(vx_load(src + cn), vx_load(src - cn)), k1)));
  2413	            }
  2414	        }
  2415	        return i;
  2416	    }
  2417	
  2418	    Mat kernel;
  2419	    int symmetryType;
  2420	};
  2421	
  2422	
  2423	struct SymmColumnVec_32f
  2424	{
  2425	    SymmColumnVec_32f() {
  2426	        symmetryType=0;
  2427	        delta = 0;
  2428	    }
  2429	    SymmColumnVec_32f(const Mat& _kernel, int _symmetryType, int, double _delta)
  2430	    {
  2431	        symmetryType = _symmetryType;
  2432	        kernel = _kernel;
  2433	        delta = (float)_delta;
  2434	        CV_Assert( (symmetryType & (KERNEL_SYMMETRICAL | KERNEL_ASYMMETRICAL)) != 0 );
  2435	    }
  2436	
  2437	    int operator()(const uchar** _src, uchar* _dst, int width) const
  2438	    {
  2439	        CV_INSTRUMENT_REGION();
  2440	
  2441	        int ksize2 = (kernel.rows + kernel.cols - 1)/2;
  2442	        const float* ky = kernel.ptr<float>() + ksize2;
  2443	        int i = 0, k;
  2444	        bool symmetrical = (symmetryType & KERNEL_SYMMETRICAL) != 0;
  2445	        const float** src = (const float**)_src;
  2446	        float* dst = (float*)_dst;
  2447	
  2448	        if( symmetrical )
  2449	        {
  2450	#if CV_AVX
  2451	            {
  2452	                const float *S, *S2;
  2453	                const __m256 d8 = _mm256_set1_ps(delta);
  2454	
  2455	                for( ; i <= width - 16; i += 16 )
  2456	                {
  2457	                    __m256 f = _mm256_set1_ps(ky[0]);
  2458	                    __m256 s0, s1;
  2459	                    __m256 x0;
  2460	                    S = src[0] + i;
  2461	                    s0 = _mm256_loadu_ps(S);
  2462	#if CV_FMA3
  2463	                    s0 = _mm256_fmadd_ps(s0, f, d8);
  2464	#else
  2465	                    s0 = _mm256_add_ps(_mm256_mul_ps(s0, f), d8);
  2466	#endif
  2467	                    s1 = _mm256_loadu_ps(S+8);
  2468	#if CV_FMA3
  2469	                    s1 = _mm256_fmadd_ps(s1, f, d8);
  2470	#else
  2471	                    s1 = _mm256_add_ps(_mm256_mul_ps(s1, f), d8);
  2472	#endif
  2473	
  2474	                    for( k = 1; k <= ksize2; k++ )
  2475	                    {
  2476	                        S = src[k] + i;
  2477	                        S2 = src[-k] + i;
  2478	                        f = _mm256_set1_ps(ky[k]);
  2479	                        x0 = _mm256_add_ps(_mm256_loadu_ps(S), _mm256_loadu_ps(S2));
  2480	#if CV_FMA3
  2481	                        s0 = _mm256_fmadd_ps(x0, f, s0);
  2482	#else
  2483	                        s0 = _mm256_add_ps(s0, _mm256_mul_ps(x0, f));
  2484	#endif
  2485	                        x0 = _mm256_add_ps(_mm256_loadu_ps(S+8), _mm256_loadu_ps(S2+8));
  2486	#if CV_FMA3
  2487	                        s1 = _mm256_fmadd_ps(x0, f, s1);
  2488	#else
  2489	                        s1 = _mm256_add_ps(s1, _mm256_mul_ps(x0, f));
  2490	#endif
  2491	                    }
  2492	
  2493	                    _mm256_storeu_ps(dst + i, s0);
  2494	                    _mm256_storeu_ps(dst + i + 8, s1);
  2495	                }
  2496	            }
  2497	#endif
  2498	            const v_float32 d4 = vx_setall_f32(delta);
  2499	            const v_float32 k0 = vx_setall_f32(ky[0]);
  2500	            for( ; i <= width - 4*VTraits<v_float32>::vlanes(); i += 4*VTraits<v_float32>::vlanes() )
  2501	            {
  2502	                v_float32 s0 = v_muladd(vx_load(src[0] + i), k0, d4);
  2503	                v_float32 s1 = v_muladd(vx_load(src[0] + i + VTraits<v_float32>::vlanes()), k0, d4);
  2504	                v_float32 s2 = v_muladd(vx_load(src[0] + i + 2*VTraits<v_float32>::vlanes()), k0, d4);
  2505	                v_float32 s3 = v_muladd(vx_load(src[0] + i + 3*VTraits<v_float32>::vlanes()), k0, d4);
  2506	                for( k = 1; k <= ksize2; k++ )
  2507	                {
  2508	                    v_float32 k1 = vx_setall_f32(ky[k]);
  2509	                    s0 = v_muladd(v_add(vx_load(src[k] + i), vx_load(src[-k] + i)), k1, s0);
  2510	                    s1 = v_muladd(v_add(vx_load(src[k] + i + VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + VTraits<v_float32>::vlanes())), k1, s1);
  2511	                    s2 = v_muladd(v_add(vx_load(src[k] + i + 2 * VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + 2 * VTraits<v_float32>::vlanes())), k1, s2);
  2512	                    s3 = v_muladd(v_add(vx_load(src[k] + i + 3 * VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + 3 * VTraits<v_float32>::vlanes())), k1, s3);
  2513	                }
  2514	                v_store(dst + i, s0);
  2515	                v_store(dst + i + VTraits<v_float32>::vlanes(), s1);
  2516	                v_store(dst + i + 2*VTraits<v_float32>::vlanes(), s2);
  2517	                v_store(dst + i + 3*VTraits<v_float32>::vlanes(), s3);
  2518	            }
  2519	            if( i <= width - 2*VTraits<v_float32>::vlanes() )
  2520	            {
  2521	                v_float32 s0 = v_muladd(vx_load(src[0] + i), k0, d4);
  2522	                v_float32 s1 = v_muladd(vx_load(src[0] + i + VTraits<v_float32>::vlanes()), k0, d4);
  2523	                for( k = 1; k <= ksize2; k++ )
  2524	                {
  2525	                    v_float32 k1 = vx_setall_f32(ky[k]);
  2526	                    s0 = v_muladd(v_add(vx_load(src[k] + i), vx_load(src[-k] + i)), k1, s0);
  2527	                    s1 = v_muladd(v_add(vx_load(src[k] + i + VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + VTraits<v_float32>::vlanes())), k1, s1);
  2528	                }
  2529	                v_store(dst + i, s0);
  2530	                v_store(dst + i + VTraits<v_float32>::vlanes(), s1);
  2531	                i += 2*VTraits<v_float32>::vlanes();
  2532	            }
  2533	            if( i <= width - VTraits<v_float32>::vlanes() )
  2534	            {
  2535	                v_float32 s0 = v_muladd(vx_load(src[0] + i), k0, d4);
  2536	                for( k = 1; k <= ksize2; k++ )
  2537	                    s0 = v_muladd(v_add(vx_load(src[k] + i), vx_load(src[-k] + i)), vx_setall_f32(ky[k]), s0);
  2538	                v_store(dst + i, s0);
  2539	                i += VTraits<v_float32>::vlanes();
  2540	            }
  2541	        }
  2542	        else
  2543	        {
  2544	            CV_DbgAssert(ksize2 > 0);
  2545	#if CV_AVX
  2546	            {
  2547	                const float *S2;
  2548	                const __m256 d8 = _mm256_set1_ps(delta);
  2549	
  2550	                for (; i <= width - 16; i += 16)
  2551	                {
  2552	                    __m256 f, s0 = d8, s1 = d8;
  2553	                    __m256 x0;
  2554	
  2555	                    for (k = 1; k <= ksize2; k++)
  2556	                    {
  2557	                        const float *S = src[k] + i;
  2558	                        S2 = src[-k] + i;
  2559	                        f = _mm256_set1_ps(ky[k]);
  2560	                        x0 = _mm256_sub_ps(_mm256_loadu_ps(S), _mm256_loadu_ps(S2));
  2561	#if CV_FMA3
  2562	                        s0 = _mm256_fmadd_ps(x0, f, s0);
  2563	#else
  2564	                        s0 = _mm256_add_ps(s0, _mm256_mul_ps(x0, f));
  2565	#endif
  2566	                        x0 = _mm256_sub_ps(_mm256_loadu_ps(S + 8), _mm256_loadu_ps(S2 + 8));
  2567	#if CV_FMA3
  2568	                        s1 = _mm256_fmadd_ps(x0, f, s1);
  2569	#else
  2570	                        s1 = _mm256_add_ps(s1, _mm256_mul_ps(x0, f));
  2571	#endif
  2572	                    }
  2573	
  2574	                    _mm256_storeu_ps(dst + i, s0);
  2575	                    _mm256_storeu_ps(dst + i + 8, s1);
  2576	                }
  2577	            }
  2578	#endif
  2579	            const v_float32 d4 = vx_setall_f32(delta);
  2580	            const v_float32 k1 = vx_setall_f32(ky[1]);
  2581	            for( ; i <= width - 4*VTraits<v_float32>::vlanes(); i += 4*VTraits<v_float32>::vlanes() )
  2582	            {
  2583	                v_float32 s0 = v_muladd(v_sub(vx_load(src[1] + i), vx_load(src[-1] + i)), k1, d4);
  2584	                v_float32 s1 = v_muladd(v_sub(vx_load(src[1] + i + VTraits<v_float32>::vlanes()), vx_load(src[-1] + i + VTraits<v_float32>::vlanes())), k1, d4);
  2585	                v_float32 s2 = v_muladd(v_sub(vx_load(src[1] + i + 2 * VTraits<v_float32>::vlanes()), vx_load(src[-1] + i + 2 * VTraits<v_float32>::vlanes())), k1, d4);
  2586	                v_float32 s3 = v_muladd(v_sub(vx_load(src[1] + i + 3 * VTraits<v_float32>::vlanes()), vx_load(src[-1] + i + 3 * VTraits<v_float32>::vlanes())), k1, d4);
  2587	                for( k = 2; k <= ksize2; k++ )
  2588	                {
  2589	                    v_float32 k2 = vx_setall_f32(ky[k]);
  2590	                    s0 = v_muladd(v_sub(vx_load(src[k] + i), vx_load(src[-k] + i)), k2, s0);
  2591	                    s1 = v_muladd(v_sub(vx_load(src[k] + i + VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + VTraits<v_float32>::vlanes())), k2, s1);
  2592	                    s2 = v_muladd(v_sub(vx_load(src[k] + i + 2 * VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + 2 * VTraits<v_float32>::vlanes())), k2, s2);
  2593	                    s3 = v_muladd(v_sub(vx_load(src[k] + i + 3 * VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + 3 * VTraits<v_float32>::vlanes())), k2, s3);
  2594	                }
  2595	                v_store(dst + i, s0);
  2596	                v_store(dst + i + VTraits<v_float32>::vlanes(), s1);
  2597	                v_store(dst + i + 2*VTraits<v_float32>::vlanes(), s2);
  2598	                v_store(dst + i + 3*VTraits<v_float32>::vlanes(), s3);
  2599	            }
  2600	            if( i <= width - 2*VTraits<v_float32>::vlanes() )
  2601	            {
  2602	                v_float32 s0 = v_muladd(v_sub(vx_load(src[1] + i), vx_load(src[-1] + i)), k1, d4);
  2603	                v_float32 s1 = v_muladd(v_sub(vx_load(src[1] + i + VTraits<v_float32>::vlanes()), vx_load(src[-1] + i + VTraits<v_float32>::vlanes())), k1, d4);
  2604	                for( k = 2; k <= ksize2; k++ )
  2605	                {
  2606	                    v_float32 k2 = vx_setall_f32(ky[k]);
  2607	                    s0 = v_muladd(v_sub(vx_load(src[k] + i), vx_load(src[-k] + i)), k2, s0);
  2608	                    s1 = v_muladd(v_sub(vx_load(src[k] + i + VTraits<v_float32>::vlanes()), vx_load(src[-k] + i + VTraits<v_float32>::vlanes())), k2, s1);
  2609	                }
  2610	                v_store(dst + i, s0);
  2611	                v_store(dst + i + VTraits<v_float32>::vlanes(), s1);
  2612	                i += 2*VTraits<v_float32>::vlanes();
  2613	            }
  2614	            if( i <= width - VTraits<v_float32>::vlanes() )
  2615	            {
  2616	                v_float32 s0 = v_muladd(v_sub(vx_load(src[1] + i), vx_load(src[-1] + i)), k1, d4);
  2617	                for( k = 2; k <= ksize2; k++ )
  2618	                    s0 = v_muladd(v_sub(vx_load(src[k] + i), vx_load(src[-k] + i)), vx_setall_f32(ky[k]), s0);
  2619	                v_store(dst + i, s0);
  2620	                i += VTraits<v_float32>::vlanes();
  2621	            }
  2622	        }
  2623	        return i;
  2624	    }
  2625	
  2626	    int symmetryType;
  2627	    float delta;
  2628	    Mat kernel;
  2629	};
  2630	
  2631	
  2632	struct SymmColumnSmallVec_32f
  2633	{
  2634	    SymmColumnSmallVec_32f() { symmetryType=0; delta = 0; }
  2635	    SymmColumnSmallVec_32f(const Mat& _kernel, int _symmetryType, int, double _delta)
  2636	    {
  2637	        symmetryType = _symmetryType;
  2638	        kernel = _kernel;
  2639	        delta = (float)_delta;
  2640	        CV_Assert( (symmetryType & (KERNEL_SYMMETRICAL | KERNEL_ASYMMETRICAL)) != 0 );
  2641	    }
  2642	
  2643	    int operator()(const uchar** _src, uchar* _dst, int width) const
  2644	    {
  2645	        CV_INSTRUMENT_REGION();
  2646	
  2647	        int ksize2 = (kernel.rows + kernel.cols - 1)/2;
  2648	        const float* ky = kernel.ptr<float>() + ksize2;
  2649	        int i = 0;
  2650	        bool symmetrical = (symmetryType & KERNEL_SYMMETRICAL) != 0;
  2651	        const float** src = (const float**)_src;
  2652	        const float *S0 = src[-1], *S1 = src[0], *S2 = src[1];
  2653	        float* dst = (float*)_dst;
  2654	
  2655	        v_float32 d4 = vx_setall_f32(delta);
  2656	        if( symmetrical )
  2657	        {
  2658	            if( fabs(ky[0]) == 2 && ky[1] == 1 )
  2659	            {
  2660	#if CV_FMA3 || CV_AVX2
  2661	                v_float32 k0 = vx_setall_f32(ky[0]);
  2662	                for( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes() )
  2663	                    v_store(dst + i, v_muladd(vx_load(S1 + i), k0, v_add(v_add(vx_load(S0 + i), vx_load(S2 + i)), d4)));
  2664	#else
  2665	                if(ky[0] > 0)
  2666	                    for( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes() )
  2667	                    {
  2668	                        v_float32 x = vx_load(S1 + i);
  2669	                        v_store(dst + i, v_add(vx_load(S0 + i), vx_load(S2 + i), d4, x, x));
  2670	                    }
  2671	                else
  2672	                    for( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes() )
  2673	                    {
  2674	                        v_float32 x = vx_load(S1 + i);
  2675	                        v_store(dst + i, v_sub(v_add(vx_load(S0 + i), vx_load(S2 + i), d4), v_add(x, x)));
  2676	                    }
  2677	#endif
  2678	            }
  2679	            else
  2680	            {
  2681	                v_float32 k0 = vx_setall_f32(ky[0]), k1 = vx_setall_f32(ky[1]);
  2682	                for ( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes() )
  2683	                    v_store(dst + i, v_muladd(v_add(vx_load(S0 + i), vx_load(S2 + i)), k1, v_muladd(vx_load(S1 + i), k0, d4)));
  2684	            }
  2685	        }
  2686	        else
  2687	        {
  2688	            if( fabs(ky[1]) == 1 && ky[1] == -ky[-1] )
  2689	            {
  2690	                if( ky[1] < 0 )
  2691	                    std::swap(S0, S2);
  2692	                for ( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes() )
  2693	                    v_store(dst + i, v_add(v_sub(vx_load(S2 + i), vx_load(S0 + i)), d4));
  2694	            }
  2695	            else
  2696	            {
  2697	                v_float32 k1 = vx_setall_f32(ky[1]);
  2698	                for ( ; i <= width - VTraits<v_float32>::vlanes(); i += VTraits<v_float32>::vlanes() )
  2699	                    v_store(dst + i, v_muladd(v_sub(vx_load(S2 + i), vx_load(S0 + i)), k1, d4));
  2700	            }
  2701	        }
  2702	        return i;
  2703	    }
  2704	
  2705	    int symmetryType;
  2706	    float delta;
  2707	    Mat kernel;
  2708	};
  2709	
  2710	
  2711	/////////////////////////////// non-separable filters ///////////////////////////////
  2712	
  2713	///////////////////////////////// 8u<->8u, 8u<->16s /////////////////////////////////
  2714	
  2715	struct FilterVec_8u
  2716	{
  2717	    FilterVec_8u() { delta = 0; _nz = 0; }
  2718	    FilterVec_8u(const Mat& _kernel, int _bits, double _delta)
  2719	    {
  2720	        Mat kernel;
  2721	        _kernel.convertTo(kernel, CV_32F, 1./(1 << _bits), 0);
  2722	        delta = (float)(_delta/(1 << _bits));
  2723	        std::vector<Point> coords;
  2724	        preprocess2DKernel(kernel, coords, coeffs);
  2725	        _nz = (int)coords.size();
  2726	    }
  2727	
  2728	    int operator()(const uchar** src, uchar* dst, int width) const
  2729	    {
  2730	        CV_INSTRUMENT_REGION();
  2731	
  2732	        CV_DbgAssert(_nz > 0);
  2733	        const float* kf = (const float*)&coeffs[0];
  2734	        int i = 0, k, nz = _nz;
  2735	
  2736	        v_float32 d4 = vx_setall_f32(delta);
  2737	        v_float32 f0 = vx_setall_f32(kf[0]);
  2738	        for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes() )
  2739	        {
  2740	            v_uint16 xl, xh;
  2741	            v_expand(vx_load(src[0] + i), xl, xh);
  2742	            v_uint32 x0, x1, x2, x3;
  2743	            v_expand(xl, x0, x1);
  2744	            v_expand(xh, x2, x3);
  2745	            v_float32 s0 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(x0)), f0, d4);
  2746	            v_float32 s1 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(x1)), f0, d4);
  2747	            v_float32 s2 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(x2)), f0, d4);
  2748	            v_float32 s3 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(x3)), f0, d4);
  2749	            for( k = 1; k < nz; k++ )
  2750	            {
  2751	                v_float32 f = vx_setall_f32(kf[k]);
  2752	                v_expand(vx_load(src[k] + i), xl, xh);
  2753	                v_expand(xl, x0, x1);
  2754	                v_expand(xh, x2, x3);
  2755	                s0 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(x0)), f, s0);
  2756	                s1 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(x1)), f, s1);
  2757	                s2 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(x2)), f, s2);
  2758	                s3 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(x3)), f, s3);
  2759	            }
  2760	            v_store(dst + i, v_pack_u(v_pack(v_round(s0), v_round(s1)), v_pack(v_round(s2), v_round(s3))));
  2761	        }
  2762	        if( i <= width - VTraits<v_uint16>::vlanes() )
  2763	        {
  2764	            v_uint32 x0, x1;
  2765	            v_expand(vx_load_expand(src[0] + i), x0, x1);
  2766	            v_float32 s0 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(x0)), f0, d4);
  2767	            v_float32 s1 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(x1)), f0, d4);
  2768	            for( k = 1; k < nz; k++ )
  2769	            {
  2770	                v_float32 f = vx_setall_f32(kf[k]);
  2771	                v_expand(vx_load_expand(src[k] + i), x0, x1);
  2772	                s0 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(x0)), f, s0);
  2773	                s1 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(x1)), f, s1);
  2774	            }
  2775	            v_pack_u_store(dst + i, v_pack(v_round(s0), v_round(s1)));
  2776	            i += VTraits<v_uint16>::vlanes();
  2777	        }
  2778	        return i;
  2779	    }
  2780	
  2781	    int _nz;
  2782	    std::vector<uchar> coeffs;
  2783	    float delta;
  2784	};
  2785	
  2786	
  2787	struct FilterVec_8u16s
  2788	{
  2789	    FilterVec_8u16s() { delta = 0; _nz = 0; }
  2790	    FilterVec_8u16s(const Mat& _kernel, int _bits, double _delta)
  2791	    {
  2792	        Mat kernel;
  2793	        _kernel.convertTo(kernel, CV_32F, 1./(1 << _bits), 0);
  2794	        delta = (float)(_delta/(1 << _bits));
  2795	        std::vector<Point> coords;
  2796	        preprocess2DKernel(kernel, coords, coeffs);
  2797	        _nz = (int)coords.size();
  2798	    }
  2799	
  2800	    int operator()(const uchar** src, uchar* _dst, int width) const
  2801	    {
  2802	        CV_INSTRUMENT_REGION();
  2803	
  2804	        CV_DbgAssert(_nz > 0);
  2805	        const float* kf = (const float*)&coeffs[0];
  2806	        short* dst = (short*)_dst;
  2807	        int i = 0, k, nz = _nz;
  2808	
  2809	        v_float32 d4 = vx_setall_f32(delta);
  2810	        v_float32 f0 = vx_setall_f32(kf[0]);
  2811	        for( ; i <= width - VTraits<v_uint8>::vlanes(); i += VTraits<v_uint8>::vlanes() )
  2812	        {
  2813	            v_uint16 xl, xh;
  2814	            v_expand(vx_load(src[0] + i), xl, xh);
  2815	            v_float32 s0 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(v_expand_low(xl))), f0, d4);
  2816	            v_float32 s1 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(v_expand_high(xl))), f0, d4);
  2817	            v_float32 s2 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(v_expand_low(xh))), f0, d4);
  2818	            v_float32 s3 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(v_expand_high(xh))), f0, d4);
  2819	            for( k = 1; k < nz; k++ )
  2820	            {
  2821	                v_float32 f = vx_setall_f32(kf[k]);
  2822	                v_expand(vx_load(src[k] + i), xl, xh);
  2823	                s0 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(v_expand_low(xl))), f, s0);
  2824	                s1 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(v_expand_high(xl))), f, s1);
  2825	                s2 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(v_expand_low(xh))), f, s2);
  2826	                s3 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(v_expand_high(xh))), f, s3);
  2827	            }
  2828	            v_store(dst + i, v_pack(v_round(s0), v_round(s1)));
  2829	            v_store(dst + i + VTraits<v_int16>::vlanes(), v_pack(v_round(s2), v_round(s3)));
  2830	        }
  2831	        if( i <= width - VTraits<v_uint16>::vlanes() )
  2832	        {
  2833	            v_uint16 x = vx_load_expand(src[0] + i);
  2834	            v_float32 s0 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(v_expand_low(x))), f0, d4);
  2835	            v_float32 s1 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(v_expand_high(x))), f0, d4);
  2836	            for( k = 1; k < nz; k++ )
  2837	            {
  2838	                v_float32 f = vx_setall_f32(kf[k]);
  2839	                x = vx_load_expand(src[k] + i);
  2840	                s0 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(v_expand_low(x))), f, s0);
  2841	                s1 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(v_expand_high(x))), f, s1);
  2842	            }
  2843	            v_store(dst + i, v_pack(v_round(s0), v_round(s1)));
  2844	            i += VTraits<v_uint16>::vlanes();
  2845	        }
  2846	        if( i <= width - VTraits<v_int32>::vlanes() )
  2847	        {
  2848	            v_float32 s0 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(vx_load_expand_q(src[0] + i))), f0, d4);
  2849	            for( k = 1; k < nz; k++ )
  2850	                s0 = v_muladd(v_cvt_f32(v_reinterpret_as_s32(vx_load_expand_q(src[k] + i))), vx_setall_f32(kf[k]), s0);
  2851	            v_pack_store(dst + i, v_round(s0));
  2852	            i += VTraits<v_int32>::vlanes();
  2853	        }
  2854	        return i;
  2855	    }
  2856	
  2857	    int _nz;
  2858	    std::vector<uchar> coeffs;
  2859	    float delta;
  2860	};
  2861	
  2862	
  2863	struct FilterVec_32f
  2864	{
  2865	    FilterVec_32f() { delta = 0; _nz = 0; }
  2866	    FilterVec_32f(const Mat& _kernel, int, double _delta)
  2867	    {
  2868	        delta = (float)_delta;
  2869	        std::vector<Point> coords;
  2870	        preprocess2DKernel(_kernel, coords, coeffs);
  2871	        _nz = (int)coords.size();
  2872	    }
  2873	
  2874	    int operator()(const uchar** _src, uchar* _dst, int width) const
  2875	    {
  2876	        CV_INSTRUMENT_REGION();
  2877	
  2878	        const float* kf = (const float*)&coeffs[0];
  2879	        const float** src = (const float**)_src;
  2880	        float* dst = (float*)_dst;
  2881	        int i = 0, k, nz = _nz;
  2882	
  2883	        v_float32 d4 = vx_setall_f32(delta);
  2884	        v_float32 f0 = vx_setall_f32(kf[0]);
  2885	        for( ; i <= width - 4*VTraits<v_float32>::vlanes(); i += 4*VTraits<v_float32>::vlanes() )
  2886	        {
  2887	            v_float32 s0 = v_muladd(vx_load(src[0] + i), f0, d4);
  2888	            v_float32 s1 = v_muladd(vx_load(src[0] + i + VTraits<v_float32>::vlanes()), f0, d4);
  2889	            v_float32 s2 = v_muladd(vx_load(src[0] + i + 2*VTraits<v_float32>::vlanes()), f0, d4);
  2890	            v_float32 s3 = v_muladd(vx_load(src[0] + i + 3*VTraits<v_float32>::vlanes()), f0, d4);
  2891	            for( k = 1; k < nz; k++ )
  2892	            {
  2893	                v_float32 f1 = vx_setall_f32(kf[k]);
  2894	                s0 = v_muladd(vx_load(src[k] + i), f1, s0);
  2895	                s1 = v_muladd(vx_load(src[k] + i + VTraits<v_float32>::vlanes()), f1, s1);
  2896	                s2 = v_muladd(vx_load(src[k] + i + 2*VTraits<v_float32>::vlanes()), f1, s2);
  2897	                s3 = v_muladd(vx_load(src[k] + i + 3*VTraits<v_float32>::vlanes()), f1, s3);
  2898	            }
  2899	            v_store(dst + i, s0);
  2900	            v_store(dst + i + VTraits<v_float32>::vlanes(), s1);
  2901	            v_store(dst + i + 2*VTraits<v_float32>::vlanes(), s2);
  2902	            v_store(dst + i + 3*VTraits<v_float32>::vlanes(), s3);
  2903	        }
  2904	        if( i <= width - 2*VTraits<v_float32>::vlanes() )
  2905	        {
  2906	            v_float32 s0 = v_muladd(vx_load(src[0] + i), f0, d4);
  2907	            v_float32 s1 = v_muladd(vx_load(src[0] + i + VTraits<v_float32>::vlanes()), f0, d4);
  2908	            for( k = 1; k < nz; k++ )
  2909	            {
  2910	                v_float32 f1 = vx_setall_f32(kf[k]);
  2911	                s0 = v_muladd(vx_load(src[k] + i), f1, s0);
  2912	                s1 = v_muladd(vx_load(src[k] + i + VTraits<v_float32>::vlanes()), f1, s1);
  2913	            }
  2914	            v_store(dst + i, s0);
  2915	            v_store(dst + i + VTraits<v_float32>::vlanes(), s1);
  2916	            i += 2*VTraits<v_float32>::vlanes();
  2917	        }
  2918	        if( i <= width - VTraits<v_float32>::vlanes() )
  2919	        {
  2920	            v_float32 s0 = v_muladd(vx_load(src[0] + i), f0, d4);
  2921	            for( k = 1; k < nz; k++ )
  2922	                s0 = v_muladd(vx_load(src[k] + i), vx_setall_f32(kf[k]), s0);
  2923	            v_store(dst + i, s0);
  2924	            i += VTraits<v_float32>::vlanes();
  2925	        }
  2926	        return i;
  2927	    }
  2928	
  2929	    int _nz;
  2930	    std::vector<uchar> coeffs;
  2931	    float delta;
  2932	};
  2933	
  2934	#else
  2935	
  2936	typedef RowNoVec RowVec_8u32s;
  2937	typedef RowNoVec RowVec_8u32f;
  2938	typedef RowNoVec RowVec_16s32f;
  2939	typedef RowNoVec RowVec_32f;
  2940	typedef SymmRowSmallNoVec SymmRowSmallVec_8u32s;
  2941	typedef SymmRowSmallNoVec SymmRowSmallVec_32f;
  2942	typedef ColumnNoVec SymmColumnVec_32s8u;
  2943	typedef ColumnNoVec SymmColumnVec_32f8u;
  2944	typedef ColumnNoVec SymmColumnVec_32s16s;
  2945	typedef ColumnNoVec SymmColumnVec_32f16s;
  2946	typedef ColumnNoVec SymmColumnVec_32f;
  2947	typedef SymmColumnSmallNoVec SymmColumnSmallVec_32s16s;
  2948	typedef SymmColumnSmallNoVec SymmColumnSmallVec_32f;
  2949	typedef FilterNoVec FilterVec_8u;
  2950	typedef FilterNoVec FilterVec_8u16s;
  2951	typedef FilterNoVec FilterVec_32f;
  2952	
  2953	#endif
  2954	
  2955	
  2956	template<typename ST, typename DT, class VecOp> struct RowFilter : public BaseRowFilter
  2957	{
  2958	    RowFilter( const Mat& _kernel, int _anchor, const VecOp& _vecOp=VecOp() )
  2959	    {
  2960	        if( _kernel.isContinuous() )
  2961	            kernel = _kernel;
  2962	        else
  2963	            _kernel.copyTo(kernel);
  2964	        anchor = _anchor;
  2965	        ksize = kernel.rows + kernel.cols - 1;
  2966	        CV_Assert( kernel.type() == DataType<DT>::type &&
  2967	                   (kernel.rows == 1 || kernel.cols == 1));
  2968	        vecOp = _vecOp;
  2969	    }
  2970	
  2971	    bool isStateless() const CV_OVERRIDE { return true; }
  2972	
  2973	    void operator()(const uchar* src, uchar* dst, int width, int cn) CV_OVERRIDE
  2974	    {
  2975	        CV_INSTRUMENT_REGION();
  2976	
  2977	        int _ksize = ksize;
  2978	        const DT* kx = kernel.ptr<DT>();
  2979	        const ST* S;
  2980	        DT* D = (DT*)dst;
  2981	        int i, k;
  2982	
  2983	        i = vecOp(src, dst, width, cn);
  2984	        width *= cn;
  2985	        #if CV_ENABLE_UNROLLED
  2986	        for( ; i <= width - 4; i += 4 )
  2987	        {
  2988	            S = (const ST*)src + i;
  2989	            DT f = kx[0];
  2990	            DT s0 = f*S[0], s1 = f*S[1], s2 = f*S[2], s3 = f*S[3];
  2991	
  2992	            for( k = 1; k < _ksize; k++ )
  2993	            {
  2994	                S += cn;
  2995	                f = kx[k];
  2996	                s0 += f*S[0]; s1 += f*S[1];
  2997	                s2 += f*S[2]; s3 += f*S[3];
  2998	            }
  2999	
  3000	            D[i] = s0; D[i+1] = s1;
  3001	            D[i+2] = s2; D[i+3] = s3;
  3002	        }
  3003	        #endif
  3004	        for( ; i < width; i++ )
  3005	        {
  3006	            S = (const ST*)src + i;
  3007	            DT s0 = kx[0]*S[0];
  3008	            for( k = 1; k < _ksize; k++ )
  3009	            {
  3010	                S += cn;
  3011	                s0 += kx[k]*S[0];
  3012	            }
  3013	            D[i] = s0;
  3014	        }
  3015	    }
  3016	
  3017	    Mat kernel;
  3018	    VecOp vecOp;
  3019	};
  3020	
  3021	
  3022	template<typename ST, typename DT, class VecOp> struct SymmRowSmallFilter :
  3023	    public RowFilter<ST, DT, VecOp>
  3024	{
  3025	    SymmRowSmallFilter( const Mat& _kernel, int _anchor, int _symmetryType,
  3026	                        const VecOp& _vecOp = VecOp())
  3027	        : RowFilter<ST, DT, VecOp>( _kernel, _anchor, _vecOp )
  3028	    {
  3029	        symmetryType = _symmetryType;
  3030	        CV_Assert( (symmetryType & (KERNEL_SYMMETRICAL | KERNEL_ASYMMETRICAL)) != 0 && this->ksize <= 5 );
  3031	    }
  3032	
  3033	    void operator()(const uchar* src, uchar* dst, int width, int cn) CV_OVERRIDE
  3034	    {
  3035	        CV_INSTRUMENT_REGION();
  3036	
  3037	        int ksize2 = this->ksize/2, ksize2n = ksize2*cn;
  3038	        const DT* kx = this->kernel.template ptr<DT>() + ksize2;
  3039	        bool symmetrical = (this->symmetryType & KERNEL_SYMMETRICAL) != 0;
  3040	        DT* D = (DT*)dst;
  3041	        int i = this->vecOp(src, dst, width, cn), j, k;
  3042	        const ST* S = (const ST*)src + i + ksize2n;
  3043	        width *= cn;
  3044	
  3045	        if( symmetrical )
  3046	        {
  3047	            if( this->ksize == 1 && kx[0] == 1 )
  3048	            {
  3049	                for( ; i <= width - 2; i += 2 )
  3050	                {
  3051	                    DT s0 = S[i], s1 = S[i+1];
  3052	                    D[i] = s0; D[i+1] = s1;
  3053	                }
  3054	                S += i;
  3055	            }
  3056	            else if( this->ksize == 3 )
  3057	            {
  3058	                if( kx[0] == 2 && kx[1] == 1 )
  3059	                    for( ; i <= width - 2; i += 2, S += 2 )
  3060	                    {
  3061	                        DT s0 = S[-cn] + S[0]*2 + S[cn], s1 = S[1-cn] + S[1]*2 + S[1+cn];
  3062	                        D[i] = s0; D[i+1] = s1;
  3063	                    }
  3064	                else if( kx[0] == -2 && kx[1] == 1 )
  3065	                    for( ; i <= width - 2; i += 2, S += 2 )
  3066	                    {
  3067	                        DT s0 = S[-cn] - S[0]*2 + S[cn], s1 = S[1-cn] - S[1]*2 + S[1+cn];
  3068	                        D[i] = s0; D[i+1] = s1;
  3069	                    }
  3070	                else
  3071	                {
  3072	                    DT k0 = kx[0], k1 = kx[1];
  3073	                    for( ; i <= width - 2; i += 2, S += 2 )
  3074	                    {
  3075	                        DT s0 = S[0]*k0 + (S[-cn] + S[cn])*k1, s1 = S[1]*k0 + (S[1-cn] + S[1+cn])*k1;
  3076	                        D[i] = s0; D[i+1] = s1;
  3077	                    }
  3078	                }
  3079	            }
  3080	            else if( this->ksize == 5 )
  3081	            {
  3082	                DT k0 = kx[0], k1 = kx[1], k2 = kx[2];
  3083	                if( k0 == -2 && k1 == 0 && k2 == 1 )
  3084	                    for( ; i <= width - 2; i += 2, S += 2 )
  3085	                    {
  3086	                        DT s0 = -2*S[0] + S[-cn*2] + S[cn*2];
  3087	                        DT s1 = -2*S[1] + S[1-cn*2] + S[1+cn*2];
  3088	                        D[i] = s0; D[i+1] = s1;
  3089	                    }
  3090	                else
  3091	                    for( ; i <= width - 2; i += 2, S += 2 )
  3092	                    {
  3093	                        DT s0 = S[0]*k0 + (S[-cn] + S[cn])*k1 + (S[-cn*2] + S[cn*2])*k2;
  3094	                        DT s1 = S[1]*k0 + (S[1-cn] + S[1+cn])*k1 + (S[1-cn*2] + S[1+cn*2])*k2;
  3095	                        D[i] = s0; D[i+1] = s1;
  3096	                    }
  3097	            }
  3098	
  3099	            for( ; i < width; i++, S++ )
  3100	            {
  3101	                DT s0 = kx[0]*S[0];
  3102	                for( k = 1, j = cn; k <= ksize2; k++, j += cn )
  3103	                    s0 += kx[k]*(S[j] + S[-j]);
  3104	                D[i] = s0;
  3105	            }
  3106	        }
  3107	        else
  3108	        {
  3109	            if( this->ksize == 3 )
  3110	            {
  3111	                if( kx[0] == 0 && kx[1] == 1 )
  3112	                    for( ; i <= width - 2; i += 2, S += 2 )
  3113	                    {
  3114	                        DT s0 = S[cn] - S[-cn], s1 = S[1+cn] - S[1-cn];
  3115	                        D[i] = s0; D[i+1] = s1;
  3116	                    }
  3117	                else
  3118	                {
  3119	                    DT k1 = kx[1];
  3120	                    for( ; i <= width - 2; i += 2, S += 2 )
  3121	                    {
  3122	                        DT s0 = (S[cn] - S[-cn])*k1, s1 = (S[1+cn] - S[1-cn])*k1;
  3123	                        D[i] = s0; D[i+1] = s1;
  3124	                    }
  3125	                }
  3126	            }
  3127	            else if( this->ksize == 5 )
  3128	            {
  3129	                DT k1 = kx[1], k2 = kx[2];
  3130	                for( ; i <= width - 2; i += 2, S += 2 )
  3131	                {
  3132	                    DT s0 = (S[cn] - S[-cn])*k1 + (S[cn*2] - S[-cn*2])*k2;
  3133	                    DT s1 = (S[1+cn] - S[1-cn])*k1 + (S[1+cn*2] - S[1-cn*2])*k2;
  3134	                    D[i] = s0; D[i+1] = s1;
  3135	                }
  3136	            }
  3137	
  3138	            for( ; i < width; i++, S++ )
  3139	            {
  3140	                DT s0 = kx[0]*S[0];
  3141	                for( k = 1, j = cn; k <= ksize2; k++, j += cn )
  3142	                    s0 += kx[k]*(S[j] - S[-j]);
  3143	                D[i] = s0;
  3144	            }
  3145	        }
  3146	    }
  3147	
  3148	    int symmetryType;
  3149	};
  3150	
  3151	
  3152	template<class CastOp, class VecOp> struct ColumnFilter : public BaseColumnFilter
  3153	{
  3154	    typedef typename CastOp::type1 ST;
  3155	    typedef typename CastOp::rtype DT;
  3156	
  3157	    ColumnFilter( const Mat& _kernel, int _anchor,
  3158	        double _delta, const CastOp& _castOp=CastOp(),
  3159	        const VecOp& _vecOp=VecOp() )
  3160	    {
  3161	        if( _kernel.isContinuous() )
  3162	            kernel = _kernel;
  3163	        else
  3164	            _kernel.copyTo(kernel);
  3165	        anchor = _anchor;
  3166	        ksize = kernel.rows + kernel.cols - 1;
  3167	        delta = saturate_cast<ST>(_delta);
  3168	        castOp0 = _castOp;
  3169	        vecOp = _vecOp;
  3170	        CV_Assert( kernel.type() == DataType<ST>::type &&
  3171	                   (kernel.rows == 1 || kernel.cols == 1));
  3172	    }
  3173	
  3174	    bool isStateless() const CV_OVERRIDE { return true; }
  3175	
  3176	    void operator()(const uchar** src, uchar* dst, int dststep, int count, int width) CV_OVERRIDE
  3177	    {
  3178	        CV_INSTRUMENT_REGION();
  3179	
  3180	        const ST* ky = kernel.template ptr<ST>();
  3181	        ST _delta = delta;
  3182	        int _ksize = ksize;
  3183	        int i, k;
  3184	        CastOp castOp = castOp0;
  3185	
  3186	        for( ; count--; dst += dststep, src++ )
  3187	        {
  3188	            DT* D = (DT*)dst;
  3189	            i = vecOp(src, dst, width);
  3190	            #if CV_ENABLE_UNROLLED
  3191	            for( ; i <= width - 4; i += 4 )
  3192	            {
  3193	                ST f = ky[0];
  3194	                const ST* S = (const ST*)src[0] + i;
  3195	                ST s0 = f*S[0] + _delta, s1 = f*S[1] + _delta,
  3196	                    s2 = f*S[2] + _delta, s3 = f*S[3] + _delta;
  3197	
  3198	                for( k = 1; k < _ksize; k++ )
  3199	                {
  3200	                    S = (const ST*)src[k] + i; f = ky[k];
  3201	                    s0 += f*S[0]; s1 += f*S[1];
  3202	                    s2 += f*S[2]; s3 += f*S[3];
  3203	                }
  3204	
  3205	                D[i] = castOp(s0); D[i+1] = castOp(s1);
  3206	                D[i+2] = castOp(s2); D[i+3] = castOp(s3);
  3207	            }
  3208	            #endif
  3209	            for( ; i < width; i++ )
  3210	            {
  3211	                ST s0 = ky[0]*((const ST*)src[0])[i] + _delta;
  3212	                for( k = 1; k < _ksize; k++ )
  3213	                    s0 += ky[k]*((const ST*)src[k])[i];
  3214	                D[i] = castOp(s0);
  3215	            }
  3216	        }
  3217	    }
  3218	
  3219	    Mat kernel;
  3220	    CastOp castOp0;
  3221	    VecOp vecOp;
  3222	    ST delta;
  3223	};
  3224	
  3225	
  3226	template<class CastOp, class VecOp> struct SymmColumnFilter : public ColumnFilter<CastOp, VecOp>
  3227	{
  3228	    typedef typename CastOp::type1 ST;
  3229	    typedef typename CastOp::rtype DT;
  3230	
  3231	    SymmColumnFilter( const Mat& _kernel, int _anchor,
  3232	        double _delta, int _symmetryType,
  3233	        const CastOp& _castOp=CastOp(),
  3234	        const VecOp& _vecOp=VecOp())
  3235	        : ColumnFilter<CastOp, VecOp>( _kernel, _anchor, _delta, _castOp, _vecOp )
  3236	    {
  3237	        symmetryType = _symmetryType;
  3238	        CV_Assert( (symmetryType & (KERNEL_SYMMETRICAL | KERNEL_ASYMMETRICAL)) != 0 );
  3239	    }
  3240	
  3241	    void operator()(const uchar** src, uchar* dst, int dststep, int count, int width) CV_OVERRIDE
  3242	    {
  3243	        CV_INSTRUMENT_REGION();
  3244	
  3245	        int ksize2 = this->ksize/2;
  3246	        const ST* ky = this->kernel.template ptr<ST>() + ksize2;
  3247	        int i, k;
  3248	        bool symmetrical = (symmetryType & KERNEL_SYMMETRICAL) != 0;
  3249	        ST _delta = this->delta;
  3250	        CastOp castOp = this->castOp0;
  3251	        src += ksize2;
  3252	
  3253	        if( symmetrical )
  3254	        {
  3255	            for( ; count--; dst += dststep, src++ )
  3256	            {
  3257	                DT* D = (DT*)dst;
  3258	                i = (this->vecOp)(src, dst, width);
  3259	                #if CV_ENABLE_UNROLLED
  3260	                for( ; i <= width - 4; i += 4 )
  3261	                {
  3262	                    ST f = ky[0];
  3263	                    const ST* S = (const ST*)src[0] + i, *S2;
  3264	                    ST s0 = f*S[0] + _delta, s1 = f*S[1] + _delta,
  3265	                        s2 = f*S[2] + _delta, s3 = f*S[3] + _delta;
  3266	
  3267	                    for( k = 1; k <= ksize2; k++ )
  3268	                    {
  3269	                        S = (const ST*)src[k] + i;
  3270	                        S2 = (const ST*)src[-k] + i;
  3271	                        f = ky[k];
  3272	                        s0 += f*(S[0] + S2[0]);
  3273	                        s1 += f*(S[1] + S2[1]);
  3274	                        s2 += f*(S[2] + S2[2]);
  3275	                        s3 += f*(S[3] + S2[3]);
  3276	                    }
  3277	
  3278	                    D[i] = castOp(s0); D[i+1] = castOp(s1);
  3279	                    D[i+2] = castOp(s2); D[i+3] = castOp(s3);
  3280	                }
  3281	                #endif
  3282	                for( ; i < width; i++ )
  3283	                {
  3284	                    ST s0 = ky[0]*((const ST*)src[0])[i] + _delta;
  3285	                    for( k = 1; k <= ksize2; k++ )
  3286	                        s0 += ky[k]*(((const ST*)src[k])[i] + ((const ST*)src[-k])[i]);
  3287	                    D[i] = castOp(s0);
  3288	                }
  3289	            }
  3290	        }
  3291	        else
  3292	        {
  3293	            for( ; count--; dst += dststep, src++ )
  3294	            {
  3295	                DT* D = (DT*)dst;
  3296	                i = this->vecOp(src, dst, width);
  3297	                #if CV_ENABLE_UNROLLED
  3298	                for( ; i <= width - 4; i += 4 )
  3299	                {
  3300	                    ST f = ky[0];
  3301	                    const ST *S, *S2;
  3302	                    ST s0 = _delta, s1 = _delta, s2 = _delta, s3 = _delta;
  3303	
  3304	                    for( k = 1; k <= ksize2; k++ )
  3305	                    {
  3306	                        S = (const ST*)src[k] + i;
  3307	                        S2 = (const ST*)src[-k] + i;
  3308	                        f = ky[k];
  3309	                        s0 += f*(S[0] - S2[0]);
  3310	                        s1 += f*(S[1] - S2[1]);
  3311	                        s2 += f*(S[2] - S2[2]);
  3312	                        s3 += f*(S[3] - S2[3]);
  3313	                    }
  3314	
  3315	                    D[i] = castOp(s0); D[i+1] = castOp(s1);
  3316	                    D[i+2] = castOp(s2); D[i+3] = castOp(s3);
  3317	                }
  3318	                #endif
  3319	                for( ; i < width; i++ )
  3320	                {
  3321	                    ST s0 = _delta;
  3322	                    for( k = 1; k <= ksize2; k++ )
  3323	                        s0 += ky[k]*(((const ST*)src[k])[i] - ((const ST*)src[-k])[i]);
  3324	                    D[i] = castOp(s0);
  3325	                }
  3326	            }
  3327	        }
  3328	    }
  3329	
  3330	    int symmetryType;
  3331	};
  3332	
  3333	
  3334	template<class CastOp, class VecOp>
  3335	struct SymmColumnSmallFilter : public SymmColumnFilter<CastOp, VecOp>
  3336	{
  3337	    typedef typename CastOp::type1 ST;
  3338	    typedef typename CastOp::rtype DT;
  3339	
  3340	    SymmColumnSmallFilter( const Mat& _kernel, int _anchor,
  3341	                           double _delta, int _symmetryType,
  3342	                           const CastOp& _castOp=CastOp(),
  3343	                           const VecOp& _vecOp=VecOp())
  3344	        : SymmColumnFilter<CastOp, VecOp>( _kernel, _anchor, _delta, _symmetryType, _castOp, _vecOp )
  3345	    {
  3346	        CV_Assert( this->ksize == 3 );
  3347	    }
  3348	
  3349	    void operator()(const uchar** src, uchar* dst, int dststep, int count, int width) CV_OVERRIDE
  3350	    {
  3351	        CV_INSTRUMENT_REGION();
  3352	
  3353	        int ksize2 = this->ksize/2;
  3354	        const ST* ky = this->kernel.template ptr<ST>() + ksize2;
  3355	        int i;
  3356	        bool symmetrical = (this->symmetryType & KERNEL_SYMMETRICAL) != 0;
  3357	        bool is_1_2_1 = ky[0] == 2 && ky[1] == 1;
  3358	        bool is_1_m2_1 = ky[0] == -2 && ky[1] == 1;
  3359	        bool is_m1_0_1 = ky[0] == 0 && (ky[1] == 1 || ky[1] == -1);
  3360	        ST f0 = ky[0], f1 = ky[1];
  3361	        ST _delta = this->delta;
  3362	        CastOp castOp = this->castOp0;
  3363	        src += ksize2;
  3364	
  3365	        for( ; count--; dst += dststep, src++ )
  3366	        {
  3367	            DT* D = (DT*)dst;
  3368	            i = (this->vecOp)(src, dst, width);
  3369	            const ST* S0 = (const ST*)src[-1];
  3370	            const ST* S1 = (const ST*)src[0];
  3371	            const ST* S2 = (const ST*)src[1];
  3372	
  3373	            if( symmetrical )
  3374	            {
  3375	                if( is_1_2_1 )
  3376	                {
  3377	                    #if CV_ENABLE_UNROLLED
  3378	                    for( ; i <= width - 4; i += 4 )
  3379	                    {
  3380	                        ST s0 = S0[i] + S1[i]*2 + S2[i] + _delta;
  3381	                        ST s1 = S0[i+1] + S1[i+1]*2 + S2[i+1] + _delta;
  3382	                        D[i] = castOp(s0);
  3383	                        D[i+1] = castOp(s1);
  3384	
  3385	                        s0 = S0[i+2] + S1[i+2]*2 + S2[i+2] + _delta;
  3386	                        s1 = S0[i+3] + S1[i+3]*2 + S2[i+3] + _delta;
  3387	                        D[i+2] = castOp(s0);
  3388	                        D[i+3] = castOp(s1);
  3389	                    }
  3390	                    #endif
  3391	                    for( ; i < width; i ++ )
  3392	                    {
  3393	                        ST s0 = S0[i] + S1[i]*2 + S2[i] + _delta;
  3394	                        D[i] = castOp(s0);
  3395	                    }
  3396	                }
  3397	                else if( is_1_m2_1 )
  3398	                {
  3399	                    #if CV_ENABLE_UNROLLED
  3400	                    for( ; i <= width - 4; i += 4 )
  3401	                    {
  3402	                        ST s0 = S0[i] - S1[i]*2 + S2[i] + _delta;
  3403	                        ST s1 = S0[i+1] - S1[i+1]*2 + S2[i+1] + _delta;
  3404	                        D[i] = castOp(s0);
  3405	                        D[i+1] = castOp(s1);
  3406	
  3407	                        s0 = S0[i+2] - S1[i+2]*2 + S2[i+2] + _delta;
  3408	                        s1 = S0[i+3] - S1[i+3]*2 + S2[i+3] + _delta;
  3409	                        D[i+2] = castOp(s0);
  3410	                        D[i+3] = castOp(s1);
  3411	                    }
  3412	                    #endif
  3413	                    for( ; i < width; i ++ )
  3414	                    {
  3415	                        ST s0 = S0[i] - S1[i]*2 + S2[i] + _delta;
  3416	                        D[i] = castOp(s0);
  3417	                    }
  3418	                }
  3419	                else
  3420	                {
  3421	                    #if CV_ENABLE_UNROLLED
  3422	                    for( ; i <= width - 4; i += 4 )
  3423	                    {
  3424	                        ST s0 = (S0[i] + S2[i])*f1 + S1[i]*f0 + _delta;
  3425	                        ST s1 = (S0[i+1] + S2[i+1])*f1 + S1[i+1]*f0 + _delta;
  3426	                        D[i] = castOp(s0);
  3427	                        D[i+1] = castOp(s1);
  3428	
  3429	                        s0 = (S0[i+2] + S2[i+2])*f1 + S1[i+2]*f0 + _delta;
  3430	                        s1 = (S0[i+3] + S2[i+3])*f1 + S1[i+3]*f0 + _delta;
  3431	                        D[i+2] = castOp(s0);
  3432	                        D[i+3] = castOp(s1);
  3433	                    }
  3434	                    #endif
  3435	                    for( ; i < width; i ++ )
  3436	                    {
  3437	                        ST s0 = (S0[i] + S2[i])*f1 + S1[i]*f0 + _delta;
  3438	                        D[i] = castOp(s0);
  3439	                    }
  3440	                }
  3441	            }
  3442	            else
  3443	            {
  3444	                if( is_m1_0_1 )
  3445	                {
  3446	                    if( f1 < 0 )
  3447	                        std::swap(S0, S2);
  3448	                    #if CV_ENABLE_UNROLLED
  3449	                    for( ; i <= width - 4; i += 4 )
  3450	                    {
  3451	                        ST s0 = S2[i] - S0[i] + _delta;
  3452	                        ST s1 = S2[i+1] - S0[i+1] + _delta;
  3453	                        D[i] = castOp(s0);
  3454	                        D[i+1] = castOp(s1);
  3455	
  3456	                        s0 = S2[i+2] - S0[i+2] + _delta;
  3457	                        s1 = S2[i+3] - S0[i+3] + _delta;
  3458	                        D[i+2] = castOp(s0);
  3459	                        D[i+3] = castOp(s1);
  3460	                    }
  3461	                    #endif
  3462	                    for( ; i < width; i ++ )
  3463	                    {
  3464	                        ST s0 = S2[i] - S0[i] + _delta;
  3465	                        D[i] = castOp(s0);
  3466	                    }
  3467	                    if( f1 < 0 )
  3468	                        std::swap(S0, S2);
  3469	                }
  3470	                else
  3471	                {
  3472	                    #if CV_ENABLE_UNROLLED
  3473	                    for( ; i <= width - 4; i += 4 )
  3474	                    {
  3475	                        ST s0 = (S2[i] - S0[i])*f1 + _delta;
  3476	                        ST s1 = (S2[i+1] - S0[i+1])*f1 + _delta;
  3477	                        D[i] = castOp(s0);
  3478	                        D[i+1] = castOp(s1);
  3479	
  3480	                        s0 = (S2[i+2] - S0[i+2])*f1 + _delta;
  3481	                        s1 = (S2[i+3] - S0[i+3])*f1 + _delta;
  3482	                        D[i+2] = castOp(s0);
  3483	                        D[i+3] = castOp(s1);
  3484	                    }
  3485	                    #endif
  3486	                    for( ; i < width; i++ )
  3487	                        D[i] = castOp((S2[i] - S0[i])*f1 + _delta);
  3488	                }
  3489	            }
  3490	        }
  3491	    }
  3492	};
  3493	
  3494	template<typename ST, typename DT> struct Cast
  3495	{
  3496	    typedef ST type1;
  3497	    typedef DT rtype;
  3498	
  3499	    DT operator()(ST val) const { return saturate_cast<DT>(val); }
  3500	};
  3501	
  3502	template<typename ST, typename DT, int bits> struct FixedPtCast
  3503	{
  3504	    typedef ST type1;
  3505	    typedef DT rtype;
  3506	    enum { SHIFT = bits, DELTA = 1 << (bits-1) };
  3507	
  3508	    DT operator()(ST val) const { return saturate_cast<DT>((val + DELTA)>>SHIFT); }
  3509	};
  3510	
  3511	template<typename ST, typename DT> struct FixedPtCastEx
  3512	{
  3513	    typedef ST type1;
  3514	    typedef DT rtype;
  3515	
  3516	    FixedPtCastEx() : SHIFT(0), DELTA(0) {}
  3517	    FixedPtCastEx(int bits) : SHIFT(bits), DELTA(bits ? 1 << (bits-1) : 0) {}
  3518	    DT operator()(ST val) const { return saturate_cast<DT>((val + DELTA)>>SHIFT); }
  3519	    int SHIFT, DELTA;
  3520	};
  3521	
  3522	
  3523	Ptr<BaseRowFilter> getLinearRowFilter(
  3524	        int srcType, int bufType,
  3525	        const Mat& kernel, int anchor,
  3526	        int symmetryType)
  3527	{
  3528	    CV_INSTRUMENT_REGION();
  3529	
  3530	    int sdepth = CV_MAT_DEPTH(srcType), ddepth = CV_MAT_DEPTH(bufType);
  3531	    int cn = CV_MAT_CN(srcType);
  3532	    CV_Assert( cn == CV_MAT_CN(bufType) &&
  3533	        ddepth >= std::max(sdepth, CV_32S) &&
  3534	        kernel.type() == ddepth );
  3535	    int ksize = kernel.rows + kernel.cols - 1;
  3536	
  3537	    if( (symmetryType & (KERNEL_SYMMETRICAL|KERNEL_ASYMMETRICAL)) != 0 && ksize <= 5 )
  3538	    {
  3539	        if( sdepth == CV_8U && ddepth == CV_32S )
  3540	            return makePtr<SymmRowSmallFilter<uchar, int, SymmRowSmallVec_8u32s> >
  3541	                (kernel, anchor, symmetryType, SymmRowSmallVec_8u32s(kernel, symmetryType));
  3542	        if( sdepth == CV_32F && ddepth == CV_32F )
  3543	            return makePtr<SymmRowSmallFilter<float, float, SymmRowSmallVec_32f> >
  3544	                (kernel, anchor, symmetryType, SymmRowSmallVec_32f(kernel, symmetryType));
  3545	    }
  3546	
  3547	    if( sdepth == CV_8U && ddepth == CV_32S )
  3548	        return makePtr<RowFilter<uchar, int, RowVec_8u32s> >
  3549	            (kernel, anchor, RowVec_8u32s(kernel));
  3550	    if( sdepth == CV_8U && ddepth == CV_32F )
  3551	        return makePtr<RowFilter<uchar, float, RowVec_8u32f> >
  3552	            (kernel, anchor, RowVec_8u32f(kernel));
  3553	    if( sdepth == CV_8U && ddepth == CV_64F )
  3554	        return makePtr<RowFilter<uchar, double, RowNoVec> >(kernel, anchor);
  3555	    if( sdepth == CV_16U && ddepth == CV_32F )
  3556	        return makePtr<RowFilter<ushort, float, RowNoVec> >(kernel, anchor);
  3557	    if( sdepth == CV_16U && ddepth == CV_64F )
  3558	        return makePtr<RowFilter<ushort, double, RowNoVec> >(kernel, anchor);
  3559	    if( sdepth == CV_16S && ddepth == CV_32F )
  3560	        return makePtr<RowFilter<short, float, RowVec_16s32f> >
  3561	                                  (kernel, anchor, RowVec_16s32f(kernel));
  3562	    if( sdepth == CV_16S && ddepth == CV_64F )
  3563	        return makePtr<RowFilter<short, double, RowNoVec> >(kernel, anchor);
  3564	    if( sdepth == CV_32F && ddepth == CV_32F )
  3565	        return makePtr<RowFilter<float, float, RowVec_32f> >
  3566	            (kernel, anchor, RowVec_32f(kernel));
  3567	    if( sdepth == CV_32F && ddepth == CV_64F )
  3568	        return makePtr<RowFilter<float, double, RowNoVec> >(kernel, anchor);
  3569	    if( sdepth == CV_64F && ddepth == CV_64F )
  3570	        return makePtr<RowFilter<double, double, RowNoVec> >(kernel, anchor);
  3571	
  3572	    CV_Error_( cv::Error::StsNotImplemented,
  3573	        ("Unsupported combination of source format (=%d), and buffer format (=%d)",
  3574	        srcType, bufType));
  3575	}
  3576	
  3577	
  3578	Ptr<BaseColumnFilter> getLinearColumnFilter(
  3579	        int bufType, int dstType,
  3580	        const Mat& kernel, int anchor,
  3581	        int symmetryType, double delta,
  3582	        int bits)
  3583	{
  3584	    CV_INSTRUMENT_REGION();
  3585	
  3586	    int sdepth = CV_MAT_DEPTH(bufType), ddepth = CV_MAT_DEPTH(dstType);
  3587	    int cn = CV_MAT_CN(dstType);
  3588	    CV_Assert( cn == CV_MAT_CN(bufType) &&
  3589	        sdepth >= std::max(ddepth, CV_32S) &&
  3590	        kernel.type() == sdepth );
  3591	
  3592	    if( !(symmetryType & (KERNEL_SYMMETRICAL|KERNEL_ASYMMETRICAL)) )
  3593	    {
  3594	        if( ddepth == CV_8U && sdepth == CV_32S )
  3595	            return makePtr<ColumnFilter<FixedPtCastEx<int, uchar>, ColumnNoVec> >
  3596	            (kernel, anchor, delta, FixedPtCastEx<int, uchar>(bits));
  3597	        if( ddepth == CV_8U && sdepth == CV_32F )
  3598	            return makePtr<ColumnFilter<Cast<float, uchar>, ColumnNoVec> >(kernel, anchor, delta);
  3599	        if( ddepth == CV_8U && sdepth == CV_64F )
  3600	            return makePtr<ColumnFilter<Cast<double, uchar>, ColumnNoVec> >(kernel, anchor, delta);
  3601	        if( ddepth == CV_16U && sdepth == CV_32F )
  3602	            return makePtr<ColumnFilter<Cast<float, ushort>, ColumnNoVec> >(kernel, anchor, delta);
  3603	        if( ddepth == CV_16U && sdepth == CV_64F )
  3604	            return makePtr<ColumnFilter<Cast<double, ushort>, ColumnNoVec> >(kernel, anchor, delta);
  3605	        if( ddepth == CV_16S && sdepth == CV_32F )
  3606	            return makePtr<ColumnFilter<Cast<float, short>, ColumnNoVec> >(kernel, anchor, delta);
  3607	        if( ddepth == CV_16S && sdepth == CV_64F )
  3608	            return makePtr<ColumnFilter<Cast<double, short>, ColumnNoVec> >(kernel, anchor, delta);
  3609	        if( ddepth == CV_32F && sdepth == CV_32F )
  3610	            return makePtr<ColumnFilter<Cast<float, float>, ColumnNoVec> >(kernel, anchor, delta);
  3611	        if( ddepth == CV_64F && sdepth == CV_64F )
  3612	            return makePtr<ColumnFilter<Cast<double, double>, ColumnNoVec> >(kernel, anchor, delta);
  3613	    }
  3614	    else
  3615	    {
  3616	        int ksize = kernel.rows + kernel.cols - 1;
  3617	        if( ksize == 3 )
  3618	        {
  3619	            if( ddepth == CV_8U && sdepth == CV_32S )
  3620	                return makePtr<SymmColumnSmallFilter<
  3621	                    FixedPtCastEx<int, uchar>, SymmColumnVec_32s8u> >
  3622	                    (kernel, anchor, delta, symmetryType, FixedPtCastEx<int, uchar>(bits),
  3623	                    SymmColumnVec_32s8u(kernel, symmetryType, bits, delta));
  3624	            if( ddepth == CV_16S && sdepth == CV_32S && bits == 0 )
  3625	                return makePtr<SymmColumnSmallFilter<Cast<int, short>,
  3626	                    SymmColumnSmallVec_32s16s> >(kernel, anchor, delta, symmetryType,
  3627	                        Cast<int, short>(), SymmColumnSmallVec_32s16s(kernel, symmetryType, bits, delta));
  3628	            if( ddepth == CV_32F && sdepth == CV_32F )
  3629	                return makePtr<SymmColumnSmallFilter<
  3630	                    Cast<float, float>,SymmColumnSmallVec_32f> >
  3631	                    (kernel, anchor, delta, symmetryType, Cast<float, float>(),
  3632	                    SymmColumnSmallVec_32f(kernel, symmetryType, 0, delta));
  3633	        }
  3634	        if( ddepth == CV_8U && sdepth == CV_32S )
  3635	            return makePtr<SymmColumnFilter<FixedPtCastEx<int, uchar>, SymmColumnVec_32s8u> >
  3636	                (kernel, anchor, delta, symmetryType, FixedPtCastEx<int, uchar>(bits),
  3637	                SymmColumnVec_32s8u(kernel, symmetryType, bits, delta));
  3638	        if( ddepth == CV_8U && sdepth == CV_32F )
  3639	            return makePtr<SymmColumnFilter<Cast<float, uchar>, SymmColumnVec_32f8u> >
  3640	                (kernel, anchor, delta, symmetryType, Cast<float, uchar>(),
  3641	                SymmColumnVec_32f8u(kernel, symmetryType, 0, delta));
  3642	        if( ddepth == CV_8U && sdepth == CV_64F )
  3643	            return makePtr<SymmColumnFilter<Cast<double, uchar>, ColumnNoVec> >
  3644	                (kernel, anchor, delta, symmetryType);
  3645	        if( ddepth == CV_16U && sdepth == CV_32F )
  3646	            return makePtr<SymmColumnFilter<Cast<float, ushort>, ColumnNoVec> >
  3647	                (kernel, anchor, delta, symmetryType);
  3648	        if( ddepth == CV_16U && sdepth == CV_64F )
  3649	            return makePtr<SymmColumnFilter<Cast<double, ushort>, ColumnNoVec> >
  3650	                (kernel, anchor, delta, symmetryType);
  3651	        if( ddepth == CV_16S && sdepth == CV_32S )
  3652	            return makePtr<SymmColumnFilter<Cast<int, short>, SymmColumnVec_32s16s> >
  3653	                (kernel, anchor, delta, symmetryType, Cast<int, short>(),
  3654	                SymmColumnVec_32s16s(kernel, symmetryType, bits, delta));
  3655	        if( ddepth == CV_16S && sdepth == CV_32F )
  3656	            return makePtr<SymmColumnFilter<Cast<float, short>, SymmColumnVec_32f16s> >
  3657	                 (kernel, anchor, delta, symmetryType, Cast<float, short>(),
  3658	                  SymmColumnVec_32f16s(kernel, symmetryType, 0, delta));
  3659	        if( ddepth == CV_16S && sdepth == CV_64F )
  3660	            return makePtr<SymmColumnFilter<Cast<double, short>, ColumnNoVec> >
  3661	                (kernel, anchor, delta, symmetryType);
  3662	        if( ddepth == CV_32F && sdepth == CV_32F )
  3663	            return makePtr<SymmColumnFilter<Cast<float, float>, SymmColumnVec_32f> >
  3664	                (kernel, anchor, delta, symmetryType, Cast<float, float>(),
  3665	                SymmColumnVec_32f(kernel, symmetryType, 0, delta));
  3666	        if( ddepth == CV_64F && sdepth == CV_64F )
  3667	            return makePtr<SymmColumnFilter<Cast<double, double>, ColumnNoVec> >
  3668	                (kernel, anchor, delta, symmetryType);
  3669	    }
  3670	
  3671	    CV_Error_( cv::Error::StsNotImplemented,
  3672	        ("Unsupported combination of buffer format (=%d), and destination format (=%d)",
  3673	        bufType, dstType));
  3674	}
  3675	
  3676	
  3677	
  3678	template<typename ST, class CastOp, class VecOp> struct Filter2D : public BaseFilter
  3679	{
  3680	    typedef typename CastOp::type1 KT;
  3681	    typedef typename CastOp::rtype DT;
  3682	
  3683	    Filter2D( const Mat& _kernel, Point _anchor,
  3684	        double _delta, const CastOp& _castOp=CastOp(),
  3685	        const VecOp& _vecOp=VecOp() )
  3686	    {
  3687	        anchor = _anchor;
  3688	        ksize = _kernel.size();
  3689	        delta = saturate_cast<KT>(_delta);
  3690	        castOp0 = _castOp;
  3691	        vecOp = _vecOp;
  3692	        CV_Assert( _kernel.type() == DataType<KT>::type );
  3693	        preprocess2DKernel( _kernel, coords, coeffs );
  3694	    }
  3695	
  3696	    bool isStateless() const CV_OVERRIDE { return true; }
  3697	
  3698	    void operator()(const uchar** src, uchar* dst, int dststep, int count, int width, int cn) CV_OVERRIDE
  3699	    {
  3700	        KT _delta = delta;
  3701	        const Point* pt = &coords[0];
  3702	        const KT* kf = (const KT*)&coeffs[0];
  3703	        int i, k, nz = (int)coords.size();
  3704	        AutoBuffer<const ST*> _kp(nz);
  3705	        const ST** kp = _kp.data();
  3706	        CastOp castOp = castOp0;
  3707	
  3708	        width *= cn;
  3709	        for( ; count > 0; count--, dst += dststep, src++ )
  3710	        {
  3711	            DT* D = (DT*)dst;
  3712	
  3713	            for( k = 0; k < nz; k++ )
  3714	                kp[k] = (const ST*)src[pt[k].y] + pt[k].x*cn;
  3715	
  3716	            i = vecOp((const uchar**)kp, dst, width);
  3717	            #if CV_ENABLE_UNROLLED
  3718	            for( ; i <= width - 4; i += 4 )
  3719	            {
  3720	                KT s0 = _delta, s1 = _delta, s2 = _delta, s3 = _delta;
  3721	
  3722	                for( k = 0; k < nz; k++ )
  3723	                {
  3724	                    const ST* sptr = kp[k] + i;
  3725	                    KT f = kf[k];
  3726	                    s0 += f*sptr[0];
  3727	                    s1 += f*sptr[1];
  3728	                    s2 += f*sptr[2];
  3729	                    s3 += f*sptr[3];
  3730	                }
  3731	
  3732	                D[i] = castOp(s0); D[i+1] = castOp(s1);
  3733	                D[i+2] = castOp(s2); D[i+3] = castOp(s3);
  3734	            }
  3735	            #endif
  3736	            for( ; i < width; i++ )
  3737	            {
  3738	                KT s0 = _delta;
  3739	                for( k = 0; k < nz; k++ )
  3740	                    s0 += kf[k]*kp[k][i];
  3741	                D[i] = castOp(s0);
  3742	            }
  3743	        }
  3744	    }
  3745	
  3746	    std::vector<Point> coords;
  3747	    std::vector<uchar> coeffs;
  3748	    KT delta;
  3749	    CastOp castOp0;
  3750	    VecOp vecOp;
  3751	};
  3752	
  3753	
  3754	Ptr<BaseFilter> getLinearFilter(
  3755	        int srcType, int dstType,
  3756	        const Mat& _kernel, Point anchor,
  3757	        double delta, int bits)
  3758	{
  3759	    CV_INSTRUMENT_REGION();
  3760	
  3761	    int sdepth = CV_MAT_DEPTH(srcType), ddepth = CV_MAT_DEPTH(dstType);
  3762	    int cn = CV_MAT_CN(srcType), kdepth = _kernel.depth();
  3763	    CV_Assert( cn == CV_MAT_CN(dstType) && ddepth >= sdepth );
  3764	
  3765	    anchor = normalizeAnchor(anchor, _kernel.size());
  3766	
  3767	    /*if( sdepth == CV_8U && ddepth == CV_8U && kdepth == CV_32S )
  3768	        return makePtr<Filter2D<uchar, FixedPtCastEx<int, uchar>, FilterVec_8u> >
  3769	            (_kernel, anchor, delta, FixedPtCastEx<int, uchar>(bits),
  3770	            FilterVec_8u(_kernel, bits, delta));
  3771	    if( sdepth == CV_8U && ddepth == CV_16S && kdepth == CV_32S )
  3772	        return makePtr<Filter2D<uchar, FixedPtCastEx<int, short>, FilterVec_8u16s> >
  3773	            (_kernel, anchor, delta, FixedPtCastEx<int, short>(bits),
  3774	            FilterVec_8u16s(_kernel, bits, delta));*/
  3775	
  3776	    kdepth = sdepth == CV_64F || ddepth == CV_64F ? CV_64F : CV_32F;
  3777	    Mat kernel;
  3778	    if( _kernel.type() == kdepth )
  3779	        kernel = _kernel;
  3780	    else
  3781	        _kernel.convertTo(kernel, kdepth, _kernel.type() == CV_32S ? 1./(1 << bits) : 1.);
  3782	
  3783	    if( sdepth == CV_8U && ddepth == CV_8U )
  3784	        return makePtr<Filter2D<uchar, Cast<float, uchar>, FilterVec_8u> >
  3785	            (kernel, anchor, delta, Cast<float, uchar>(), FilterVec_8u(kernel, 0, delta));
  3786	    if( sdepth == CV_8U && ddepth == CV_16U )
  3787	        return makePtr<Filter2D<uchar,
  3788	            Cast<float, ushort>, FilterNoVec> >(kernel, anchor, delta);
  3789	    if( sdepth == CV_8U && ddepth == CV_16S )
  3790	        return makePtr<Filter2D<uchar, Cast<float, short>, FilterVec_8u16s> >
  3791	            (kernel, anchor, delta, Cast<float, short>(), FilterVec_8u16s(kernel, 0, delta));
  3792	    if( sdepth == CV_8U && ddepth == CV_32F )
  3793	        return makePtr<Filter2D<uchar,
  3794	            Cast<float, float>, FilterNoVec> >(kernel, anchor, delta);
  3795	    if( sdepth == CV_8U && ddepth == CV_64F )
  3796	        return makePtr<Filter2D<uchar,
  3797	            Cast<double, double>, FilterNoVec> >(kernel, anchor, delta);
  3798	
  3799	    if( sdepth == CV_16U && ddepth == CV_16U )
  3800	        return makePtr<Filter2D<ushort,
  3801	            Cast<float, ushort>, FilterNoVec> >(kernel, anchor, delta);
  3802	    if( sdepth == CV_16U && ddepth == CV_32F )
  3803	        return makePtr<Filter2D<ushort,
  3804	            Cast<float, float>, FilterNoVec> >(kernel, anchor, delta);
  3805	    if( sdepth == CV_16U && ddepth == CV_64F )
  3806	        return makePtr<Filter2D<ushort,
  3807	            Cast<double, double>, FilterNoVec> >(kernel, anchor, delta);
  3808	
  3809	    if( sdepth == CV_16S && ddepth == CV_16S )
  3810	        return makePtr<Filter2D<short,
  3811	            Cast<float, short>, FilterNoVec> >(kernel, anchor, delta);
  3812	    if( sdepth == CV_16S && ddepth == CV_32F )
  3813	        return makePtr<Filter2D<short,
  3814	            Cast<float, float>, FilterNoVec> >(kernel, anchor, delta);
  3815	    if( sdepth == CV_16S && ddepth == CV_64F )
  3816	        return makePtr<Filter2D<short,
  3817	            Cast<double, double>, FilterNoVec> >(kernel, anchor, delta);
  3818	
  3819	    if( sdepth == CV_32F && ddepth == CV_32F )
  3820	        return makePtr<Filter2D<float, Cast<float, float>, FilterVec_32f> >
  3821	            (kernel, anchor, delta, Cast<float, float>(), FilterVec_32f(kernel, 0, delta));
  3822	    if( sdepth == CV_64F && ddepth == CV_64F )
  3823	        return makePtr<Filter2D<double,
  3824	            Cast<double, double>, FilterNoVec> >(kernel, anchor, delta);
  3825	
  3826	    CV_Error_( cv::Error::StsNotImplemented,
  3827	        ("Unsupported combination of source format (=%d), and destination format (=%d)",
  3828	        srcType, dstType));
  3829	}
  3830	
  3831	#endif
  3832	CV_CPU_OPTIMIZATION_NAMESPACE_END
  3833	} // namespace
