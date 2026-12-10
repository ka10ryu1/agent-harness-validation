     1	// This file is a part of OpenCV project.
     2	// See opencv/LICENSE and http://opencv.org/license.html for the actual licensing terms.
     3	// See also opencv/doc/LICENSE_CHANGE_NOTICE.txt. Below is the original license:
     4	
     5	/*
     6	By downloading, copying, installing or using the software you agree to this license.
     7	If you do not agree to this license, do not download, install,
     8	copy or use the software.
     9	
    10	
    11	                          License Agreement
    12	               For Open Source Computer Vision Library
    13	                       (3-clause BSD License)
    14	
    15	Redistribution and use in source and binary forms, with or without modification,
    16	are permitted provided that the following conditions are met:
    17	
    18	  * Redistributions of source code must retain the above copyright notice,
    19	    this list of conditions and the following disclaimer.
    20	
    21	  * Redistributions in binary form must reproduce the above copyright notice,
    22	    this list of conditions and the following disclaimer in the documentation
    23	    and/or other materials provided with the distribution.
    24	
    25	  * Neither the names of the copyright holders nor the names of the contributors
    26	    may be used to endorse or promote products derived from this software
    27	    without specific prior written permission.
    28	
    29	This software is provided by the copyright holders and contributors "as is" and
    30	any express or implied warranties, including, but not limited to, the implied
    31	warranties of merchantability and fitness for a particular purpose are disclaimed.
    32	In no event shall copyright holders or contributors be liable for any direct,
    33	indirect, incidental, special, exemplary, or consequential damages
    34	(including, but not limited to, procurement of substitute goods or services;
    35	loss of use, data, or profits; or business interruption) however caused
    36	and on any theory of liability, whether in contract, strict liability,
    37	or tort (including negligence or otherwise) arising in any way out of
    38	the use of this software, even if advised of the possibility of such damage.
    39	*/
    40	
    41	#ifndef __OPENCV_IMGPROC_FILTERENGINE_HPP__
    42	#define __OPENCV_IMGPROC_FILTERENGINE_HPP__
    43	
    44	#include "opencv2/imgproc.hpp"
    45	
    46	namespace cv
    47	{
    48	
    49	//! type of the kernel
    50	enum
    51	{
    52	    KERNEL_GENERAL      = 0, // the kernel is generic. No any type of symmetry or other properties.
    53	    KERNEL_SYMMETRICAL  = 1, // kernel[i] == kernel[ksize-i-1] , and the anchor is at the center
    54	    KERNEL_ASYMMETRICAL = 2, // kernel[i] == -kernel[ksize-i-1] , and the anchor is at the center
    55	    KERNEL_SMOOTH       = 4, // all the kernel elements are non-negative and summed to 1
    56	    KERNEL_INTEGER      = 8  // all the kernel coefficients are integer numbers
    57	};
    58	
    59	/*!
    60	 The Base Class for 1D or Row-wise Filters
    61	
    62	 This is the base class for linear or non-linear filters that process 1D data.
    63	 In particular, such filters are used for the "horizontal" filtering parts in separable filters.
    64	
    65	 Several functions in OpenCV return Ptr<BaseRowFilter> for the specific types of filters,
    66	 and those pointers can be used directly or within cv::FilterEngine.
    67	*/
    68	class BaseRowFilter
    69	{
    70	public:
    71	    //! the default constructor
    72	    BaseRowFilter();
    73	    //! the destructor
    74	    virtual ~BaseRowFilter();
    75	    //! the filtering operator. Must be overridden in the derived classes. The horizontal border interpolation is done outside of the class.
    76	    virtual void operator()(const uchar* src, uchar* dst, int width, int cn) = 0;
    77	    //! returns true if the filter holds no mutable state between calls (safe for concurrent tile-parallel invocation)
    78	    virtual bool isStateless() const { return false; }
    79	
    80	    int ksize;
    81	    int anchor;
    82	};
    83	
    84	
    85	/*!
    86	 The Base Class for Column-wise Filters
    87	
    88	 This is the base class for linear or non-linear filters that process columns of 2D arrays.
    89	 Such filters are used for the "vertical" filtering parts in separable filters.
    90	
    91	 Several functions in OpenCV return Ptr<BaseColumnFilter> for the specific types of filters,
    92	 and those pointers can be used directly or within cv::FilterEngine.
    93	
    94	 Unlike cv::BaseRowFilter, cv::BaseColumnFilter may have some context information,
    95	 i.e. box filter keeps the sliding sum of elements. To reset the state BaseColumnFilter::reset()
    96	 must be called (e.g. the method is called by cv::FilterEngine)
    97	 */
    98	class BaseColumnFilter
    99	{
   100	public:
   101	    //! the default constructor
   102	    BaseColumnFilter();
   103	    //! the destructor
   104	    virtual ~BaseColumnFilter();
   105	    //! the filtering operator. Must be overridden in the derived classes. The vertical border interpolation is done outside of the class.
   106	    virtual void operator()(const uchar** src, uchar* dst, int dststep, int dstcount, int width) = 0;
   107	    //! resets the internal buffers, if any
   108	    virtual void reset();
   109	    //! returns true if the filter holds no mutable state between calls (safe for concurrent tile-parallel invocation)
   110	    virtual bool isStateless() const { return false; }
   111	
   112	    int ksize;
   113	    int anchor;
   114	};
   115	
   116	/*!
   117	 The Base Class for Row-Column Filters
   118	
   119	 This is the base class for linear or non-linear filters that process both rows and columns of 2D arrays.
   120	 Such filters are used for smaller kernels 3x3 and 5x5 with combined separable Row filtering followed by Column filtering without intermediate buffer.
   121	
   122	 Several functions in OpenCV return Ptr<BaseRowColumnFilter> for the specific types of filters,
   123	 and those pointers can be used directly or within cv::FilterEngine.
   124	
   125	 Unlike cv::BaseFilter, cv::BaseRowColumnFilter takes separable packed row and column kernels instead of full 2D kernel.
   126	 */
   127	class BaseRowColumnFilter
   128	{
   129	public:
   130	    //! the default constructor
   131	    BaseRowColumnFilter();
   132	    //! the destructor
   133	    virtual ~BaseRowColumnFilter();
   134	    //! the filtering operator. Must be overridden in the derived classes. All border interpolation is done outside of the class.
   135	    virtual void operator()(const uchar* src, uchar* dst, int src_stride, int dst_stride, int width, int height, int cn) = 0;
   136	    //! resets the internal buffers, if any
   137	    virtual void reset();
   138	
   139	    int ksize;
   140	    int anchor;
   141	    //! narrower rows (in elements, width*cn) are filtered by the separable row and column filters instead
   142	    int minWidth;
   143	};
   144	
   145	/*!
   146	 The Base Class for Non-Separable 2D Filters.
   147	
   148	 This is the base class for linear or non-linear 2D filters.
   149	
   150	 Several functions in OpenCV return Ptr<BaseFilter> for the specific types of filters,
   151	 and those pointers can be used directly or within cv::FilterEngine.
   152	
   153	 Similar to cv::BaseColumnFilter, the class may have some context information,
   154	 that should be reset using BaseFilter::reset() method before processing the new array.
   155	*/
   156	class BaseFilter
   157	{
   158	public:
   159	    //! the default constructor
   160	    BaseFilter();
   161	    //! the destructor
   162	    virtual ~BaseFilter();
   163	    //! the filtering operator. The horizontal and the vertical border interpolation is done outside of the class.
   164	    virtual void operator()(const uchar** src, uchar* dst, int dststep, int dstcount, int width, int cn) = 0;
   165	    //! resets the internal buffers, if any
   166	    virtual void reset();
   167	    //! returns true if the filter holds no mutable state between calls (safe for concurrent tile-parallel invocation)
   168	    virtual bool isStateless() const { return false; }
   169	
   170	    Size ksize;
   171	    Point anchor;
   172	};
   173	
   174	
   175	/*!
   176	 The Main Class for Image Filtering.
   177	
   178	 The class can be used to apply an arbitrary filtering operation to an image.
   179	 It contains all the necessary intermediate buffers, it computes extrapolated values
   180	 of the "virtual" pixels outside of the image etc.
   181	 Pointers to the initialized cv::FilterEngine instances
   182	 are returned by various OpenCV functions, such as cv::createSeparableLinearFilter(),
   183	 cv::createLinearFilter(), cv::createGaussianFilter(), cv::createDerivFilter(),
   184	 cv::createBoxFilter() and cv::createMorphologyFilter().
   185	
   186	 Using the class you can process large images by parts and build complex pipelines
   187	 that include filtering as some of the stages. If all you need is to apply some pre-defined
   188	 filtering operation, you may use cv::filter2D(), cv::erode(), cv::dilate() etc.
   189	 functions that create FilterEngine internally.
   190	
   191	 Here is the example on how to use the class to implement Laplacian operator, which is the sum of
   192	 second-order derivatives. More complex variant for different types is implemented in cv::Laplacian().
   193	
   194	 \code
   195	 void laplace_f(const Mat& src, Mat& dst)
   196	 {
   197	     CV_Assert( src.type() == CV_32F );
   198	     // make sure the destination array has the proper size and type
   199	     dst.create(src.size(), src.type());
   200	
   201	     // get the derivative and smooth kernels for d2I/dx2.
   202	     // for d2I/dy2 we could use the same kernels, just swapped
   203	     Mat kd, ks;
   204	     getSobelKernels( kd, ks, 2, 0, ksize, false, ktype );
   205	
   206	     // let's process 10 source rows at once
   207	     int DELTA = std::min(10, src.rows);
   208	     Ptr<FilterEngine> Fxx = createSeparableLinearFilter(src.type(),
   209	     dst.type(), kd, ks, Point(-1,-1), 0, borderType, borderType, Scalar() );
   210	     Ptr<FilterEngine> Fyy = createSeparableLinearFilter(src.type(),
   211	     dst.type(), ks, kd, Point(-1,-1), 0, borderType, borderType, Scalar() );
   212	
   213	     int y = Fxx->start(src), dsty = 0, dy = 0;
   214	     Fyy->start(src);
   215	     const uchar* sptr = src.data + y*src.step;
   216	
   217	     // allocate the buffers for the spatial image derivatives;
   218	     // the buffers need to have more than DELTA rows, because at the
   219	     // last iteration the output may take max(kd.rows-1,ks.rows-1)
   220	     // rows more than the input.
   221	     Mat Ixx( DELTA + kd.rows - 1, src.cols, dst.type() );
   222	     Mat Iyy( DELTA + kd.rows - 1, src.cols, dst.type() );
   223	
   224	     // inside the loop we always pass DELTA rows to the filter
   225	     // (note that the "proceed" method takes care of possible overflow, since
   226	     // it was given the actual image height in the "start" method)
   227	     // on output we can get:
   228	     //  * < DELTA rows (the initial buffer accumulation stage)
   229	     //  * = DELTA rows (settled state in the middle)
   230	     //  * > DELTA rows (then the input image is over, but we generate
   231	     //                  "virtual" rows using the border mode and filter them)
   232	     // this variable number of output rows is dy.
   233	     // dsty is the current output row.
   234	     // sptr is the pointer to the first input row in the portion to process
   235	     for( ; dsty < dst.rows; sptr += DELTA*src.step, dsty += dy )
   236	     {
   237	         Fxx->proceed( sptr, (int)src.step, DELTA, Ixx.data, (int)Ixx.step );
   238	         dy = Fyy->proceed( sptr, (int)src.step, DELTA, d2y.data, (int)Iyy.step );
   239	         if( dy > 0 )
   240	         {
   241	             Mat dstripe = dst.rowRange(dsty, dsty + dy);
   242	             add(Ixx.rowRange(0, dy), Iyy.rowRange(0, dy), dstripe);
   243	         }
   244	     }
   245	 }
   246	 \endcode
   247	*/
   248	class FilterEngine
   249	{
   250	public:
   251	    //! the default constructor
   252	    FilterEngine();
   253	    //! the full constructor. Either _filter2D or both _rowFilter and _columnFilter must be non-empty.
   254	    FilterEngine(const Ptr<BaseFilter>& _filter2D,
   255	                 const Ptr<BaseRowFilter>& _rowFilter,
   256	                 const Ptr<BaseColumnFilter>& _columnFilter,
   257	                 const Ptr<BaseRowColumnFilter>& _rowColumnFilter,
   258	                 int srcType, int dstType, int bufType,
   259	                 int _rowBorderType = BORDER_REPLICATE,
   260	                 int _columnBorderType = -1,
   261	                 const Scalar& _borderValue = Scalar());
   262	    //! the destructor
   263	    virtual ~FilterEngine();
   264	    //! reinitializes the engine. The previously assigned filters are released.
   265	    void init(const Ptr<BaseFilter>& _filter2D,
   266	              const Ptr<BaseRowFilter>& _rowFilter,
   267	              const Ptr<BaseColumnFilter>& _columnFilter,
   268	              const Ptr<BaseRowColumnFilter>& _rowColumnFilter,
   269	              int srcType, int dstType, int bufType,
   270	              int _rowBorderType = BORDER_REPLICATE,
   271	              int _columnBorderType = -1,
   272	              const Scalar& _borderValue = Scalar());
   273	
   274	    //! starts filtering of the specified ROI of an image of size wholeSize.
   275	    virtual int start(const cv::Size &wholeSize, const cv::Size &sz, const cv::Point &ofs);
   276	    //! starts filtering of the specified ROI of the specified image.
   277	    virtual int start(const Mat& src, const cv::Size &wsz, const cv::Point &ofs);
   278	    //! processes the next srcCount rows of the image.
   279	    virtual int proceed(const uchar* src, int srcStep, int srcCount,
   280	                        uchar* dst, int dstStep);
   281	    //! applies filter to the specified ROI of the image. if srcRoi=(0,0,-1,-1), the whole image is filtered.
   282	    virtual void apply(const Mat& src, Mat& dst, const cv::Size &wsz, const cv::Point &ofs);
   283	
   284	    //! returns true if the filter is separable
   285	    bool isSeparable() const { return !filter2D; }
   286	    bool isRowColumnSeparable() const { return rowColumnFilter != nullptr; }
   287	
   288	    //! returns the number
   289	    int remainingInputRows() const;
   290	    int remainingOutputRows() const;
   291	
   292	    //! returns true if the engine's filters are entirely stateless and thus safe for 2D parallel block chunking
   293	    bool isStateless() const;
   294	
   295	    int srcType;
   296	    int dstType;
   297	    int bufType;
   298	    Size ksize;
   299	    Point anchor;
   300	    int maxWidth;
   301	    Size wholeSize;
   302	    Rect roi;
   303	    int dx1;
   304	    int dx2;
   305	    int rowBorderType;
   306	    int columnBorderType;
   307	    std::vector<int> borderTab;
   308	    int borderElemSize;
   309	    std::vector<uchar> ringBuf;
   310	    std::vector<uchar> srcRow;
   311	    std::vector<uchar> constBorderValue;
   312	    std::vector<uchar> constBorderRow;
   313	    int bufStep;
   314	    int startY;
   315	    int startY0;
   316	    int endY;
   317	    int rowCount;
   318	    int dstY;
   319	    std::vector<uchar*> rows;
   320	
   321	    Ptr<BaseFilter> filter2D;
   322	    Ptr<BaseRowFilter> rowFilter;
   323	    Ptr<BaseColumnFilter> columnFilter;
   324	    Ptr<BaseRowColumnFilter> rowColumnFilter;
   325	};
   326	
   327	
   328	//! returns type (one of KERNEL_*) of 1D or 2D kernel specified by its coefficients.
   329	int getKernelType(InputArray kernel, Point anchor);
   330	
   331	//! returns the primitive row filter with the specified kernel
   332	Ptr<BaseRowFilter> getLinearRowFilter(int srcType, int bufType,
   333	                                            InputArray kernel, int anchor,
   334	                                            int symmetryType);
   335	
   336	//! returns the primitive column filter with the specified kernel
   337	Ptr<BaseColumnFilter> getLinearColumnFilter(int bufType, int dstType,
   338	                                            InputArray kernel, int anchor,
   339	                                            int symmetryType, double delta = 0,
   340	                                            int bits = 0);
   341	
   342	//! returns 2D filter with the specified kernel
   343	Ptr<BaseFilter> getLinearFilter(int srcType, int dstType,
   344	                                           InputArray kernel,
   345	                                           Point anchor = Point(-1,-1),
   346	                                           double delta = 0, int bits = 0);
   347	
   348	//! returns the separable linear filter engine
   349	Ptr<FilterEngine> createSeparableLinearFilter(int srcType, int dstType,
   350	                          InputArray rowKernel, InputArray columnKernel,
   351	                          Point anchor = Point(-1,-1), double delta = 0,
   352	                          int rowBorderType = BORDER_DEFAULT,
   353	                          int columnBorderType = -1,
   354	                          const Scalar& borderValue = Scalar());
   355	
   356	//! returns the non-separable linear filter engine
   357	Ptr<FilterEngine> createLinearFilter(int srcType, int dstType,
   358	                 InputArray kernel, Point _anchor = Point(-1,-1),
   359	                 double delta = 0, int rowBorderType = BORDER_DEFAULT,
   360	                 int columnBorderType = -1, const Scalar& borderValue = Scalar());
   361	
   362	//! returns the Gaussian filter engine
   363	Ptr<FilterEngine> createGaussianFilter( int type, Size ksize,
   364	                                    double sigma1, double sigma2 = 0,
   365	                                    int borderType = BORDER_DEFAULT);
   366	
   367	//! returns filter engine for the generalized Sobel operator
   368	Ptr<FilterEngine> createDerivFilter( int srcType, int dstType,
   369	                                        int dx, int dy, int ksize,
   370	                                        int borderType = BORDER_DEFAULT );
   371	
   372	//! returns horizontal 1D box filter
   373	Ptr<BaseRowFilter> getRowSumFilter(int srcType, int sumType,
   374	                                              int ksize, int anchor = -1);
   375	
   376	//! returns vertical 1D box filter
   377	Ptr<BaseColumnFilter> getColumnSumFilter( int sumType, int dstType,
   378	                                                     int ksize, int anchor = -1,
   379	                                                     double scale = 1);
   380	
   381	//! returns combined Row-column separable filter
   382	Ptr<BaseRowColumnFilter> getRowColumnSumFilter(int srcType, int dstType,
   383	                                                     int ksize,
   384	                                                     double scale);
   385	
   386	//! returns box filter engine
   387	Ptr<FilterEngine> createBoxFilter( int srcType, int dstType, Size ksize,
   388	                                              Point anchor = Point(-1,-1),
   389	                                              bool normalize = true,
   390	                                              int borderType = BORDER_DEFAULT);
   391	
   392	
   393	//! returns horizontal 1D morphological filter
   394	Ptr<BaseRowFilter> getMorphologyRowFilter(int op, int type, int ksize, int anchor = -1);
   395	
   396	//! returns vertical 1D morphological filter
   397	Ptr<BaseColumnFilter> getMorphologyColumnFilter(int op, int type, int ksize, int anchor = -1);
   398	
   399	//! returns 2D morphological filter
   400	Ptr<BaseFilter> getMorphologyFilter(int op, int type, InputArray kernel,
   401	                                               Point anchor = Point(-1,-1));
   402	
   403	//! returns morphological filter engine. Only MORPH_ERODE and MORPH_DILATE are supported.
   404	CV_EXPORTS Ptr<FilterEngine> createMorphologyFilter(int op, int type, InputArray kernel,
   405	                                                    Point anchor = Point(-1,-1), int rowBorderType = BORDER_CONSTANT,
   406	                                                    int columnBorderType = -1,
   407	                                                    const Scalar& borderValue = morphologyDefaultBorderValue());
   408	
   409	static inline Point normalizeAnchor( Point anchor, Size ksize )
   410	{
   411	   if( anchor.x == -1 )
   412	       anchor.x = ksize.width/2;
   413	   if( anchor.y == -1 )
   414	       anchor.y = ksize.height/2;
   415	   CV_Assert( anchor.inside(Rect(0, 0, ksize.width, ksize.height)) );
   416	   return anchor;
   417	}
   418	
   419	void preprocess2DKernel( const Mat& kernel, std::vector<Point>& coords, std::vector<uchar>& coeffs );
   420	void crossCorr( const Mat& src, const Mat& templ, Mat& dst,
   421	               Point anchor=Point(0,0), double delta=0,
   422	               int borderType=BORDER_REFLECT_101 );
   423	
   424	}
   425	
   426	#ifdef HAVE_IPP_IW
   427	static inline bool ippiCheckAnchor(cv::Point anchor, cv::Size ksize)
   428	{
   429	    anchor = cv::normalizeAnchor(anchor, ksize);
   430	    if(anchor.x != ((ksize.width-1)/2) || anchor.y != ((ksize.height-1)/2))
   431	        return 0;
   432	    else
   433	        return 1;
   434	}
   435	#endif
   436	
   437	#endif
