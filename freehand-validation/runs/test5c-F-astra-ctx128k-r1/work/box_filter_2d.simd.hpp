     1	// This file is part of OpenCV project.
     2	// It is subject to the license terms in the LICENSE file found in the top-level directory
     3	// of this distribution and at http://opencv.org/license.html.
     4	// Copyright (C) 2025-2026, Advanced Micro Devices, all rights reserved.
     5	
     6	// 2D (row+column combined) Sum3x3 / Sum5x5 filters for boxFilter / blur.
     7	// These are SIMD-optimized rowColumnFilter implementations that process
     8	// both row and column passes in a single traversal.
     9	
    10	#if (CV_SIMD || CV_SIMD_SCALABLE)
    11	// Sum3x3/Sum5x5: 32-bit sums of 16-bit pixels, same rounding as the separable ColumnSum
    12	static inline v_uint32 roundScale(const v_uint32& s, const v_float32& v_scale)
    13	{ return v_reinterpret_as_u32(v_round(v_mul(v_cvt_f32(v_reinterpret_as_s32(s)), v_scale))); }
    14	static inline v_int32 roundScale(const v_int32& s, const v_float32& v_scale)
    15	{ return v_round(v_mul(v_cvt_f32(s), v_scale)); }
    16	template<typename V>
    17	static inline V roundScale(const V& s, const v_float32&) { return s; }
    18	
    19	// Sum3x3sameType/Sum5x5sameType
    20	static inline v_int32 scaleSameType(const v_int32& s, double, const v_float32& v_scale)
    21	{ return v_round(v_mul(v_cvt_f32(s), v_scale)); }
    22	#endif
    23	
    24	template<typename ET, typename AT>
    25	static inline ET scaleSum(AT s, double scale) { return saturate_cast<ET>(s * scale); }
    26	
    27	// Rows and x range of one call for a (2R+1)x(2R+1) kernel. The caller peels the image
    28	// border rows, so every call produces 'height' output rows starting at dst row 0 (src row 0
    29	// is the first tap row), and the first/last R columns are left to the caller.
    30	template<int R>
    31	struct BoxFilter2DRange
    32	{
    33	    BoxFilter2DRange( int width, int height, int cn )
    34	        : rows(height), xbegin(R*cn), xend((width - R)*cn) {}
    35	    int rows, xbegin, xend;
    36	};
    37	
    38	// Moves the last vector strip back so it ends at xend. It then overlaps the previous strip,
    39	// which is fine because the caller never runs the filter in place.
    40	template<int R>
    41	static inline bool boxFilter2DStrip( int& x, int step, const BoxFilter2DRange<R>& r )
    42	{
    43	    if( x > r.xend - step )
    44	    {
    45	        if( x == r.xbegin )
    46	            return false;
    47	        x = r.xend - step;
    48	    }
    49	    return true;
    50	}
    51	
    52	// Horizontal sum of the 2R+1 taps around p. Floating-point sums depend on the association,
    53	// so the scalar and vector versions add in the same order.
    54	template<int R> struct BoxTaps;
    55	
    56	template<> struct BoxTaps<1>
    57	{
    58	    template<typename WT, typename T> static inline WT sum( const T* p, int cn )
    59	    { return ((WT)p[-cn] + (WT)p[0]) + (WT)p[cn]; }
    60	#if (CV_SIMD || CV_SIMD_SCALABLE)
    61	    template<class L, typename T> static inline auto vsum( const T* p, int cn ) -> decltype(L::ld(p))
    62	    { return v_add(v_add(L::ld(p - cn), L::ld(p)), L::ld(p + cn)); }
    63	#endif
    64	};
    65	
    66	template<> struct BoxTaps<2>
    67	{
    68	    template<typename WT, typename T> static inline WT sum( const T* p, int cn )
    69	    { return (((WT)p[-cn*2] + (WT)p[-cn]) + ((WT)p[0] + (WT)p[cn])) + (WT)p[cn*2]; }
    70	#if (CV_SIMD || CV_SIMD_SCALABLE)
    71	    template<class L, typename T> static inline auto vsum( const T* p, int cn ) -> decltype(L::ld(p))
    72	    { return v_add(v_add(v_add(L::ld(p - cn*2), L::ld(p - cn)), v_add(L::ld(p), L::ld(p + cn))), L::ld(p + cn*2)); }
    73	#endif
    74	};
    75	
    76	#if (CV_SIMD || CV_SIMD_SCALABLE)
    77	struct BoxLoad
    78	{
    79	    template<typename T> static inline auto ld( const T* p ) -> decltype(vx_load(p)) { return vx_load(p); }
    80	};
    81	struct BoxLoadExpand
    82	{
    83	    template<typename T> static inline auto ld( const T* p ) -> decltype(vx_load_expand(p)) { return vx_load_expand(p); }
    84	};
    85	
    86	// Widened row sums of one vector of ET pixels, split into its low and high halves.
    87	template<int R, typename ET, typename VFT>
    88	static inline void boxRowSumExpand( const ET* p, int cn, VFT& lo, VFT& hi )
    89	{
    90	    lo = BoxTaps<R>::template vsum<BoxLoadExpand>(p, cn);
    91	    hi = BoxTaps<R>::template vsum<BoxLoadExpand>(p + VTraits<VFT>::vlanes(), cn);
    92	}
    93	#endif
    94	
    95	template<int SCALE_T, typename ET>
    96	struct BoxTailOut
    97	{
    98	    explicit BoxTailOut( double _scale ) : scale(_scale) {}
    99	    template<typename AT> inline ET operator()( AT s ) const
   100	    { return SCALE_T == APPLY_SCALING ? scaleSum<ET>(s, scale) : saturate_cast<ET>(s); }
   101	    double scale;
   102	};
   103	
   104	// round(s/25) for the normalized 8u 5x5 kernel
   105	struct BoxTailDiv25
   106	{
   107	    inline uchar operator()( int s ) const { return (uchar)((s + 12) / 25); }
   108	};
   109	
   110	// Scalar columns [x, r.xend): row sums in WT, the column sum in WT's arithmetic type.
   111	template<int R, typename WT, typename ET, class Out>
   112	static inline void boxFilter2DTail( const uchar* src, uchar* dst, int src_stride, int dst_stride,
   113	                                    const BoxFilter2DRange<R>& r, int x, int cn, const Out& out )
   114	{
   115	    typedef decltype(WT() + WT()) AT;
   116	    const int src_inc = src_stride / (int)sizeof(ET);
   117	    for( ; x < r.xend; x++ )
   118	    {
   119	        const ET* s = (const ET*)src + x;
   120	        WT b[2*R + 1];
   121	        for( int k = 0; k < 2*R; k++, s += src_inc )
   122	            b[k] = BoxTaps<R>::template sum<WT>(s, cn);
   123	        for( int j = 0; j < r.rows; j++, s += src_inc )
   124	        {
   125	            b[2*R] = BoxTaps<R>::template sum<WT>(s, cn);
   126	            AT sum = b[1] + b[0];
   127	            for( int k = 2; k <= 2*R; k++ )
   128	                sum += b[k];
   129	            ((ET*)(dst + (ptrdiff_t)j*dst_stride))[x] = out(sum);
   130	            for( int k = 0; k < 2*R; k++ )
   131	                b[k] = b[k + 1];
   132	        }
   133	    }
   134	}
   135	
   136	template<int SCALE_T, typename ET, typename WET, typename VET, typename VFT>
   137	struct Sum3x3 :
   138	        public BaseRowColumnFilter
   139	{
   140	    Sum3x3( int _ksize, double _scale ) :
   141	        BaseRowColumnFilter()
   142	    {
   143	        ksize = _ksize;
   144	        scale = _scale;
   145	#if (CV_SIMD || CV_SIMD_SCALABLE)
   146	        minWidth = 2*VTraits<VET>::vlanes() + 8;
   147	#endif
   148	    }
   149	    virtual void reset() CV_OVERRIDE { }
   150	
   151	    virtual void operator()(const uchar* src, uchar* dst, int src_stride, int dst_stride, int width, int height, int cn) CV_OVERRIDE
   152	    {
   153	        CV_INSTRUMENT_REGION();
   154	        const BoxFilter2DRange<1> r(width, height, cn);
   155	        int x = r.xbegin;
   156	
   157	#if (CV_SIMD || CV_SIMD_SCALABLE)
   158	        const int src_inc = src_stride / (int)sizeof(ET);
   159	        const ET* src_ptr = (const ET*)src;
   160	        v_float32 v_scale = vx_setall_f32((float)scale);
   161	        const int VECSZ = VTraits<VET>::vlanes();
   162	        const int VECSZ_2 = VECSZ << 1;
   163	
   164	        VFT b00, b01, b00v1, b01v1;
   165	        VFT b10, b11, b10v1, b11v1;
   166	        VFT b20, b21, b20v1, b21v1;
   167	
   168	        for (; x < r.xend; x += (VECSZ_2))
   169	        {
   170	            if( !boxFilter2DStrip(x, VECSZ_2, r) )
   171	                break;
   172	            const ET* src_0 = src_ptr + x ;
   173	            const ET* src_1 = src_0 + src_inc;
   174	            const ET* src_2 = src_1 + src_inc;
   175	
   176	            //row 0 and 1
   177	            boxRowSumExpand<1>(src_0, cn, b00, b01);
   178	            boxRowSumExpand<1>(src_0 + VECSZ, cn, b00v1, b01v1);
   179	            boxRowSumExpand<1>(src_1, cn, b10, b11);
   180	            boxRowSumExpand<1>(src_1 + VECSZ, cn, b10v1, b11v1);
   181	
   182	            for (int j = 0; j < r.rows; j++)
   183	            {
   184	                ET* dstx = (ET*)(dst + (ptrdiff_t)j*dst_stride);
   185	                dstx += x;
   186	                b00   = v_add(b00, b10);
   187	                b00v1 = v_add(b00v1, b10v1);
   188	                b01   = v_add(b01, b11);
   189	                b01v1 = v_add(b01v1, b11v1);
   190	
   191	                boxRowSumExpand<1>(src_2, cn, b20, b21);
   192	                boxRowSumExpand<1>(src_2 + VECSZ, cn, b20v1, b21v1);
   193	                src_2 += src_inc;
   194	
   195	                b00   = v_add(b20, b00);
   196	                b00v1 = v_add(b20v1, b00v1);
   197	                b01   = v_add(b21, b01);
   198	                b01v1 = v_add(b21v1, b01v1);
   199	
   200	                if (SCALE_T==APPLY_SCALING)
   201	                {
   202	                    b00   = roundScale(b00, v_scale);
   203	                    b00v1 = roundScale(b00v1, v_scale);
   204	                    b01   = roundScale(b01, v_scale);
   205	                    b01v1 = roundScale(b01v1, v_scale);
   206	                }
   207	                v_store(dstx, v_pack(b00, b01));
   208	                v_store(dstx + VECSZ, v_pack(b00v1, b01v1));
   209	
   210	                b00 = b10; b01 = b11;
   211	                b10 = b20; b11 = b21;
   212	                b00v1 = b10v1; b01v1 = b11v1;
   213	                b10v1 = b20v1; b11v1 = b21v1;
   214	            }
   215	        }
   216	#endif
   217	        boxFilter2DTail<1, WET, ET>(src, dst, src_stride, dst_stride, r, x, cn, BoxTailOut<SCALE_T, ET>(scale));
   218	    }
   219	
   220	    double scale;
   221	};
   222	
   223	// Normalized 3x3 box filter for uchar -> uchar. Works in one-vector strips with
   224	// 16-bit sums; column-major traversal keeps row sums in registers across rows.
   225	struct Sum3x3_8u :
   226	        public BaseRowColumnFilter
   227	{
   228	    Sum3x3_8u( int _ksize, double _scale ) :
   229	        BaseRowColumnFilter()
   230	    {
   231	        ksize = _ksize;
   232	        scale = _scale;
   233	#if (CV_SIMD || CV_SIMD_SCALABLE)
   234	        minWidth = VTraits<v_uint8>::vlanes() + 8;
   235	#endif
   236	    }
   237	    virtual void reset() CV_OVERRIDE { }
   238	
   239	    virtual void operator()(const uchar* src, uchar* dst, int src_stride, int dst_stride, int width, int height, int cn) CV_OVERRIDE
   240	    {
   241	        CV_INSTRUMENT_REGION();
   242	        const BoxFilter2DRange<1> r(width, height, cn);
   243	        int x = r.xbegin;
   244	
   245	#if (CV_SIMD || CV_SIMD_SCALABLE)
   246	        const int src_inc = src_stride;
   247	        const int VECSZ8 = VTraits<v_uint8>::vlanes();
   248	
   249	        // mul_hi(s + 4, 7282) == round(s/9) exactly for every s <= 9*255
   250	        v_uint16 v_4 = vx_setall_u16(5);
   251	        v_uint16 v_mulFactor = vx_setall_u16(7282);
   252	
   253	        for (; x < r.xend; x += VECSZ8)
   254	        {
   255	            if( !boxFilter2DStrip(x, VECSZ8, r) )
   256	                break;
   257	            const uchar* src_0 = src + x;
   258	            const uchar* src_1 = src_0 + src_inc;
   259	            const uchar* src_2 = src_1 + src_inc;
   260	
   261	            v_uint16 r0_lo, r0_hi, r1_lo, r1_hi;
   262	            boxRowSumExpand<1>(src_0, cn, r0_lo, r0_hi);
   263	            boxRowSumExpand<1>(src_1, cn, r1_lo, r1_hi);
   264	
   265	            for (int j = 0; j < r.rows; j++)
   266	            {
   267	                uchar* dstx = dst + (ptrdiff_t)j*dst_stride + x;
   268	
   269	                v_uint16 r2_lo, r2_hi;
   270	                boxRowSumExpand<1>(src_2, cn, r2_lo, r2_hi);
   271	                src_2 += src_inc;
   272	
   273	                // Column sums (3x3 box sum)
   274	                v_uint16 s_lo = v_add(v_add(r0_lo, r1_lo), r2_lo);
   275	                v_uint16 s_hi = v_add(v_add(r0_hi, r1_hi), r2_hi);
   276	
   277	                s_lo = v_mul_hi(v_add(s_lo, v_4), v_mulFactor);
   278	                s_hi = v_mul_hi(v_add(s_hi, v_4), v_mulFactor);
   279	
   280	                v_store(dstx, v_pack(s_lo, s_hi));
   281	
   282	                // Slide window
   283	                r0_lo = r1_lo; r0_hi = r1_hi;
   284	                r1_lo = r2_lo; r1_hi = r2_hi;
   285	            }
   286	        }
   287	#endif
   288	        boxFilter2DTail<1, int, uchar>(src, dst, src_stride, dst_stride, r, x, cn, BoxTailOut<APPLY_SCALING, uchar>(scale));
   289	    }
   290	
   291	    double scale;
   292	};
   293	
   294	template<int SCALE_T, typename ET, typename VET>
   295	struct Sum3x3sameType :
   296	        public BaseRowColumnFilter
   297	{
   298	    Sum3x3sameType( int _ksize, double _scale ) :
   299	        BaseRowColumnFilter()
   300	    {
   301	        ksize = _ksize;
   302	        scale = _scale;
   303	#if (CV_SIMD || CV_SIMD_SCALABLE)
   304	        minWidth = 4*VTraits<VET>::vlanes() + 8;
   305	#endif
   306	    }
   307	    virtual void reset() CV_OVERRIDE { }
   308	
   309	#if (CV_SIMD || CV_SIMD_SCALABLE)
   310	    static inline void loadRowAdd(const ET* src, int VECSZ, int cn, VET &r, VET &rv1, VET &rv2, VET &rv3)
   311	    {
   312	        r   = BoxTaps<1>::vsum<BoxLoad>(src, cn);
   313	        rv1 = BoxTaps<1>::vsum<BoxLoad>(src + VECSZ, cn);
   314	        rv2 = BoxTaps<1>::vsum<BoxLoad>(src + VECSZ*2, cn);
   315	        rv3 = BoxTaps<1>::vsum<BoxLoad>(src + VECSZ*3, cn);
   316	    }
   317	#endif
   318	
   319	    virtual void operator()(const uchar* src, uchar* dst, int src_stride, int dst_stride, int width, int height, int cn) CV_OVERRIDE
   320	    {
   321	        CV_INSTRUMENT_REGION();
   322	        const BoxFilter2DRange<1> r(width, height, cn);
   323	        int x = r.xbegin;
   324	
   325	#if (CV_SIMD || CV_SIMD_SCALABLE)
   326	        double _scale = scale;
   327	        const int src_inc = src_stride / (int)sizeof(ET);
   328	        v_float32 _v_scale = vx_setall_f32((float)_scale);
   329	        const int VECSZ = VTraits<VET>::vlanes();
   330	        const int VECSZ_2 = VECSZ<<1;
   331	        const int VECSZ_3 = VECSZ*3;
   332	        const int VECSZ_4 = VECSZ<<2;
   333	
   334	        VET b0, b1, b2;
   335	        VET b0v1, b1v1, b2v1;
   336	        VET b0v2, b1v2, b2v2;
   337	        VET b0v3, b1v3, b2v3;
   338	
   339	        const ET* src_ptr = (const ET*)src;
   340	        for (; x < r.xend; x += (VECSZ_4))
   341	        {
   342	            if( !boxFilter2DStrip(x, VECSZ_4, r) )
   343	                break;
   344	            const ET* src_0 = src_ptr +x ;
   345	            const ET* src_1 = src_0 + src_inc;
   346	            const ET* src_2 = src_1 + src_inc;
   347	
   348	            //row 0 and 1
   349	            loadRowAdd(src_0, VECSZ, cn, b0, b0v1, b0v2, b0v3);
   350	            loadRowAdd(src_1, VECSZ, cn, b1, b1v1, b1v2, b1v3);
   351	
   352	            for (int j = 0; j < r.rows; j++)
   353	            {
   354	                ET* dstx = (ET*)(dst + (ptrdiff_t)j*dst_stride);
   355	                loadRowAdd(src_2, VECSZ, cn, b2, b2v1, b2v2, b2v3);
   356	                src_2 += src_inc;
   357	
   358	                b0   = v_add(b2, v_add(b0, b1));
   359	                b0v1 = v_add(b2v1, v_add(b0v1, b1v1));
   360	                b0v2 = v_add(b2v2, v_add(b0v2, b1v2));
   361	                b0v3 = v_add(b2v3, v_add(b0v3, b1v3));
   362	                if (SCALE_T==APPLY_SCALING)
   363	                {
   364	                    b0 = scaleSameType(b0, _scale, _v_scale);
   365	                    b0v1 = scaleSameType(b0v1, _scale, _v_scale);
   366	                    b0v2 = scaleSameType(b0v2, _scale, _v_scale);
   367	                    b0v3 = scaleSameType(b0v3, _scale, _v_scale);
   368	                }
   369	                vx_store(dstx + x, b0);
   370	                vx_store(dstx + x + VECSZ, b0v1);
   371	                vx_store(dstx + x + VECSZ_2, b0v2);
   372	                vx_store(dstx + x + VECSZ_3, b0v3);
   373	                b0 = b1; b0v1 = b1v1; b0v2 = b1v2; b0v3 = b1v3;
   374	                b1 = b2; b1v1 = b2v1; b1v2 = b2v2; b1v3 = b2v3;
   375	            }
   376	        }
   377	#endif
   378	        boxFilter2DTail<1, ET, ET>(src, dst, src_stride, dst_stride, r, x, cn, BoxTailOut<SCALE_T, ET>(scale));
   379	    }
   380	
   381	    double scale;
   382	};
   383	
   384	
   385	template<int SCALE_T, typename ET, typename WET, typename VET, typename VFT>
   386	struct Sum5x5 :
   387	        public BaseRowColumnFilter
   388	{
   389	    Sum5x5( int _ksize, double _scale ) :
   390	        BaseRowColumnFilter()
   391	    {
   392	        ksize = _ksize;
   393	        scale = _scale;
   394	#if (CV_SIMD || CV_SIMD_SCALABLE)
   395	        minWidth = VTraits<VET>::vlanes() + 16;
   396	#endif
   397	    }
   398	    virtual void reset() CV_OVERRIDE { }
   399	
   400	    virtual void operator()(const uchar* src, uchar* dst, int src_stride, int dst_stride, int width, int height, int cn) CV_OVERRIDE
   401	    {
   402	        CV_INSTRUMENT_REGION();
   403	        const BoxFilter2DRange<2> r(width, height, cn);
   404	        int x = r.xbegin;
   405	
   406	#if (CV_SIMD || CV_SIMD_SCALABLE)
   407	        const int src_inc = src_stride / (int)sizeof(ET);
   408	        const int dst_inc = dst_stride / (int)sizeof(ET);
   409	        v_float32 v_scale = vx_setall_f32((float)scale);
   410	
   411	        const ET* src_ptr = (const ET*)src;
   412	        const int VECSZ = VTraits<VET>::vlanes();
   413	
   414	        VFT b00, b01, b10, b11, b20, b21, b30, b31, b40, b41;
   415	
   416	        for (; x < r.xend; x += VECSZ)
   417	        {
   418	            if( !boxFilter2DStrip(x, VECSZ, r) )
   419	                break;
   420	            const ET* src_0 = src_ptr + x;
   421	            const ET* src_1 = src_0 + src_inc;
   422	            const ET* src_2 = src_1 + src_inc;
   423	            const ET* src_3 = src_2 + src_inc;
   424	            const ET* src_4 = src_3 + src_inc;
   425	
   426	            boxRowSumExpand<2>(src_0, cn, b00, b01);
   427	            boxRowSumExpand<2>(src_1, cn, b10, b11);
   428	            boxRowSumExpand<2>(src_2, cn, b20, b21);
   429	            boxRowSumExpand<2>(src_3, cn, b30, b31);
   430	            ET* dstx = (ET*)dst;
   431	            dstx += x;
   432	
   433	            VFT bsum0, bsum1, b0, b1;
   434	            bsum0   = v_add(v_add(b10, b00), v_add(b20, b30));
   435	            bsum1   = v_add(v_add(b11, b01), v_add(b21, b31));
   436	            for (int j = 0; j < r.rows; j++)
   437	            {
   438	                boxRowSumExpand<2>(src_4, cn, b40, b41);
   439	                src_4 += src_inc;
   440	                b0 = bsum0 = v_add(bsum0, b40);
   441	                b1 = bsum1 = v_add(bsum1, b41);
   442	                if (SCALE_T==APPLY_SCALING)
   443	                {
   444	                    b0 = roundScale(bsum0, v_scale);
   445	                    b1 = roundScale(bsum1, v_scale);
   446	                }
   447	                v_store(dstx, v_pack(b0, b1));
   448	                bsum0 = v_sub(bsum0, b00);
   449	                bsum1 = v_sub(bsum1, b01);
   450	
   451	                b00 = b10; b01 = b11;
   452	                b10 = b20; b11 = b21;
   453	                b20 = b30; b21 = b31;
   454	                b30 = b40; b31 = b41;
   455	                dstx += dst_inc;
   456	            }
   457	        }
   458	#endif
   459	        boxFilter2DTail<2, WET, ET>(src, dst, src_stride, dst_stride, r, x, cn, BoxTailOut<SCALE_T, ET>(scale));
   460	    }
   461	    double scale;
   462	};
   463	
   464	// Normalized 5x5 box filter for uchar -> uchar, laid out like Sum3x3_8u.
   465	struct Sum5x5_8u :
   466	        public BaseRowColumnFilter
   467	{
   468	    Sum5x5_8u( int _ksize, double _scale ) :
   469	        BaseRowColumnFilter()
   470	    {
   471	        ksize = _ksize;
   472	        scale = _scale;
   473	#if (CV_SIMD || CV_SIMD_SCALABLE)
   474	        minWidth = VTraits<v_uint8>::vlanes() + 16;
   475	#endif
   476	    }
   477	    virtual void reset() CV_OVERRIDE { }
   478	
   479	    virtual void operator()(const uchar* src, uchar* dst, int src_stride, int dst_stride, int width, int height, int cn) CV_OVERRIDE
   480	    {
   481	        CV_INSTRUMENT_REGION();
   482	        const BoxFilter2DRange<2> r(width, height, cn);
   483	        int x = r.xbegin;
   484	
   485	#if (CV_SIMD || CV_SIMD_SCALABLE)
   486	        const int src_inc = src_stride;
   487	        const int VECSZ8 = VTraits<v_uint8>::vlanes();
   488	
   489	        // mul_hi(s + 12, 5243) >> 1 == round(s/25) exactly for every s <= 25*255;
   490	        // no 16-bit multiplier with a 16-bit shift is exact over that range
   491	        v_uint16 v_12 = vx_setall_u16(12);
   492	        v_uint16 v_mulFactor = vx_setall_u16(5244);
   493	
   494	        for (; x < r.xend; x += VECSZ8)
   495	        {
   496	            if( !boxFilter2DStrip(x, VECSZ8, r) )
   497	                break;
   498	            const uchar* src_0 = src + x;
   499	            const uchar* src_4 = src_0 + src_inc*4;
   500	            uchar* dstx = dst + x;
   501	
   502	            v_uint16 r0_lo, r0_hi, r1_lo, r1_hi, r2_lo, r2_hi, r3_lo, r3_hi;
   503	            boxRowSumExpand<2>(src_0, cn, r0_lo, r0_hi);
   504	            boxRowSumExpand<2>(src_0 + src_inc, cn, r1_lo, r1_hi);
   505	            boxRowSumExpand<2>(src_0 + src_inc*2, cn, r2_lo, r2_hi);
   506	            boxRowSumExpand<2>(src_0 + src_inc*3, cn, r3_lo, r3_hi);
   507	            v_uint16 s_lo = v_add(v_add(r0_lo, r1_lo), v_add(r2_lo, r3_lo));
   508	            v_uint16 s_hi = v_add(v_add(r0_hi, r1_hi), v_add(r2_hi, r3_hi));
   509	
   510	            for (int j = 0; j < r.rows; j++)
   511	            {
   512	                v_uint16 r4_lo, r4_hi;
   513	                boxRowSumExpand<2>(src_4, cn, r4_lo, r4_hi);
   514	                src_4 += src_inc;
   515	
   516	                s_lo = v_add(s_lo, r4_lo);
   517	                s_hi = v_add(s_hi, r4_hi);
   518	                v_uint16 o_lo = v_shr<1>(v_mul_hi(v_add(s_lo, v_12), v_mulFactor));
   519	                v_uint16 o_hi = v_shr<1>(v_mul_hi(v_add(s_hi, v_12), v_mulFactor));
   520	                v_store(dstx, v_pack(o_lo, o_hi));
   521	                dstx += dst_stride;
   522	
   523	                s_lo = v_sub(s_lo, r0_lo);
   524	                s_hi = v_sub(s_hi, r0_hi);
   525	                r0_lo = r1_lo; r0_hi = r1_hi;
   526	                r1_lo = r2_lo; r1_hi = r2_hi;
   527	                r2_lo = r3_lo; r2_hi = r3_hi;
   528	                r3_lo = r4_lo; r3_hi = r4_hi;
   529	            }
   530	        }
   531	#endif
   532	        boxFilter2DTail<2, int, uchar>(src, dst, src_stride, dst_stride, r, x, cn, BoxTailDiv25());
   533	    }
   534	
   535	    double scale;
   536	};
   537	
   538	template<int SCALE_T, typename ET,  typename VET>
   539	struct Sum5x5sameType :
   540	        public BaseRowColumnFilter
   541	{
   542	    Sum5x5sameType( int _ksize, double _scale ) :
   543	        BaseRowColumnFilter()
   544	    {
   545	        ksize = _ksize;
   546	        scale = _scale;
   547	#if (CV_SIMD || CV_SIMD_SCALABLE)
   548	        minWidth = 4*VTraits<VET>::vlanes() + 16;
   549	#endif
   550	    }
   551	    virtual void reset() CV_OVERRIDE { }
   552	#if (CV_SIMD || CV_SIMD_SCALABLE)
   553	    static inline void loadRowAdd(const ET* src, int VECSZ, int cn, VET &r, VET &rv1, VET &rv2, VET &rv3)
   554	    {
   555	        r   = BoxTaps<2>::vsum<BoxLoad>(src, cn);
   556	        rv1 = BoxTaps<2>::vsum<BoxLoad>(src + VECSZ, cn);
   557	        rv2 = BoxTaps<2>::vsum<BoxLoad>(src + VECSZ*2, cn);
   558	        rv3 = BoxTaps<2>::vsum<BoxLoad>(src + VECSZ*3, cn);
   559	    }
   560	#endif
   561	    virtual void operator()(const uchar* src, uchar* dst, int src_stride, int dst_stride, int width, int height, int cn) CV_OVERRIDE
   562	    {
   563	        CV_INSTRUMENT_REGION();
   564	        const BoxFilter2DRange<2> r(width, height, cn);
   565	        int x = r.xbegin;
   566	
   567	#if (CV_SIMD || CV_SIMD_SCALABLE)
   568	        double _scale = scale;
   569	        const int src_inc = src_stride / (int)sizeof(ET);
   570	        v_float32 _v_scale = vx_setall_f32((float)_scale);
   571	        const int VECSZ = VTraits<VET>::vlanes();
   572	        const int VECSZ_2 = VECSZ<<1;
   573	        const int VECSZ_3 = VECSZ*3;
   574	        const int VECSZ_4 = VECSZ<<2;
   575	        for (; x < r.xend; x += VECSZ_4)
   576	        {
   577	            if( !boxFilter2DStrip(x, VECSZ_4, r) )
   578	                break;
   579	            const ET* src_0 = ((const ET*)src) + x;
   580	            const ET* src_1 = src_0 + src_inc;
   581	            const ET* src_2 = src_1 + src_inc;
   582	            const ET* src_3 = src_2 + src_inc;
   583	            const ET* src_4 = src_3 + src_inc;
   584	
   585	            VET b0, b1, b2, b3;
   586	            VET b0v1, b1v1, b2v1, b3v1;
   587	            VET b0v2, b1v2, b2v2, b3v2;
   588	            VET b0v3, b1v3, b2v3, b3v3;
   589	            VET sum, sumv1, sumv2, sumv3;
   590	
   591	            // row 0 to 3
   592	            loadRowAdd(src_0, VECSZ, cn, b0, b0v1, b0v2, b0v3);
   593	            loadRowAdd(src_1, VECSZ, cn, b1, b1v1, b1v2, b1v3);
   594	            loadRowAdd(src_2, VECSZ, cn, b2, b2v1, b2v2, b2v3);
   595	            loadRowAdd(src_3, VECSZ, cn, b3, b3v1, b3v2, b3v3);
   596	
   597	            sum = v_add(v_add(b1, b0), v_add(b2, b3));
   598	            sumv1 = v_add(v_add(b1v1, b0v1), v_add(b2v1, b3v1));
   599	            sumv2 = v_add(v_add(b1v2, b0v2), v_add(b2v2, b3v2));
   600	            sumv3 = v_add(v_add(b1v3, b0v3), v_add(b2v3, b3v3));
   601	
   602	            for (int j = 0; j < r.rows; j++)
   603	            {
   604	                ET* dstx = (ET*)(dst + (ptrdiff_t)j*dst_stride);
   605	                VET b4, b4v1, b4v2, b4v3;
   606	                // row 4
   607	                loadRowAdd(src_4, VECSZ, cn, b4, b4v1, b4v2, b4v3);
   608	                src_4 += src_inc;
   609	
   610	                sum = v_add(sum, b4);
   611	                sumv1 = v_add(sumv1, b4v1);
   612	                sumv2 = v_add(sumv2, b4v2);
   613	                sumv3 = v_add(sumv3, b4v3);
   614	                VET out = sum, outv1 = sumv1, outv2 = sumv2, outv3 = sumv3;
   615	                if (SCALE_T==APPLY_SCALING)
   616	                {
   617	                    out = scaleSameType(out, _scale, _v_scale);
   618	                    outv1 = scaleSameType(outv1, _scale, _v_scale);
   619	                    outv2 = scaleSameType(outv2, _scale, _v_scale);
   620	                    outv3 = scaleSameType(outv3, _scale, _v_scale);
   621	                }
   622	                v_store(dstx + x, out);
   623	                v_store(dstx + x + VECSZ, outv1);
   624	                v_store(dstx + x + VECSZ_2, outv2);
   625	                v_store(dstx + x + VECSZ_3, outv3);
   626	
   627	                sum   = v_sub(sum, b0);
   628	                sumv1 = v_sub(sumv1, b0v1);
   629	                sumv2 = v_sub(sumv2, b0v2);
   630	                sumv3 = v_sub(sumv3, b0v3);
   631	
   632	                b0 = b1; b0v1 = b1v1; b0v2 = b1v2; b0v3 = b1v3;
   633	                b1 = b2; b1v1 = b2v1; b1v2 = b2v2; b1v3 = b2v3;
   634	                b2 = b3; b2v1 = b3v1; b2v2 = b3v2; b2v3 = b3v3;
   635	                b3 = b4; b3v1 = b4v1; b3v2 = b4v2; b3v3 = b4v3;
   636	            }
   637	        }
   638	#endif
   639	        boxFilter2DTail<2, ET, ET>(src, dst, src_stride, dst_stride, r, x, cn, BoxTailOut<SCALE_T, ET>(scale));
   640	    }
   641	    double scale;
   642	};
