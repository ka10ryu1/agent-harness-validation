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
    16	// Copyright (C) 2025-2026, Advanced Micro Devices, all rights reserved.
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
    46	#include "opencv2/core/hal/intrin.hpp"
    47	#include <cstddef>
    48	#include <type_traits>
    49	
    50	namespace cv {
    51	CV_CPU_OPTIMIZATION_NAMESPACE_BEGIN
    52	// forward declarations
    53	Ptr<BaseRowFilter> getRowSumFilter(int srcType, int sumType, int ksize, int anchor);
    54	Ptr<BaseColumnFilter> getColumnSumFilter(int sumType, int dstType, int ksize, int anchor, double scale);
    55	Ptr<BaseRowColumnFilter> getRowColumnSumFilter(int srcType, int dstType, int ksize, double scale);
    56	Ptr<FilterEngine> createBoxFilter(int srcType, int dstType, Size ksize,
    57	                                  Point anchor, bool normalize, int borderType);
    58	
    59	void blockSum(const Mat& src, Mat& dst, Size ksize, Point anchor,
    60	              const Size &wsz, const Point &ofs, bool normalize, int borderType);
    61	
    62	Ptr<BaseRowFilter> getSqrRowSumFilter(int srcType, int sumType, int ksize, int anchor);
    63	
    64	
    65	
    66	#ifndef CV_CPU_OPTIMIZATION_DECLARATIONS_ONLY
    67	/****************************************************************************************\
    68	                                         Box Filter
    69	\****************************************************************************************/
    70	
    71	namespace {
    72	
    73	// Kept outside the align-loops region below: forcing 64-byte alignment on the
    74	// separable sliding window is the Zen 5 ksize 7/21 regression.
    75	template<typename T, typename ST>
    76	struct RowSumSeparableSIMD
    77	{
    78	    static bool apply(const T*, ST*, int, int, int) { return false; }
    79	};
    80	
    81	#if defined(__GNUC__)
    82	#define CV_BOX_NOINLINE __attribute__((noinline))
    83	#else
    84	#define CV_BOX_NOINLINE
    85	#endif
    86	
    87	template<typename T, typename ST>
    88	CV_BOX_NOINLINE void rowSlideScalarCn1(const T* s, ST* D, int len, int kcn)
    89	{
    90	    ST sum = 0;
    91	    for( int i = 0; i < kcn; i++ )
    92	        sum += (ST)s[i];
    93	    D[0] = sum;
    94	    for( int i = 0; i < len - 1; i++ )
    95	    {
    96	        sum += (ST)s[i + kcn] - (ST)s[i];
    97	        D[i + 1] = sum;
    98	    }
    99	}
   100	
   101	template<typename T, typename ST>
   102	CV_BOX_NOINLINE void rowSlideScalarCn3(const T* s, ST* D, int len, int kcn)
   103	{
   104	    ST s0 = 0, s1 = 0, s2 = 0;
   105	    for( int i = 0; i < kcn; i += 3 )
   106	    {
   107	        s0 += (ST)s[i];
   108	        s1 += (ST)s[i + 1];
   109	        s2 += (ST)s[i + 2];
   110	    }
   111	    D[0] = s0; D[1] = s1; D[2] = s2;
   112	    for( int i = 0; i < len - 3; i += 3 )
   113	    {
   114	        s0 += (ST)s[i + kcn] - (ST)s[i];
   115	        s1 += (ST)s[i + kcn + 1] - (ST)s[i + 1];
   116	        s2 += (ST)s[i + kcn + 2] - (ST)s[i + 2];
   117	        D[i + 3] = s0; D[i + 4] = s1; D[i + 5] = s2;
   118	    }
   119	}
   120	
   121	#if CV_SIMD && !CV_SIMD_SCALABLE
   122	// Separable integer row sum (every ksize other than 3 and 5, including 7, 21,
   123	// and blur 16x16). 256-bit vectors are used even in the AVX-512 build: the
   124	// 512-bit rotate expands through a mask and is slow.
   125	
   126	#if CV_SIMD256
   127	typedef v_int32x8 RowS32;
   128	typedef v_uint32x8 RowU32;
   129	typedef v_int16x16 RowS16;
   130	typedef v_uint16x16 RowU16;
   131	typedef v_uint8x32 RowU8;
   132	enum { kRowS32 = 8, kRowS16 = 16, kRowU8 = 32 };
   133	inline RowS32 rowBcastS32(int v) { return v256_setall_s32(v); }
   134	inline RowU16 rowBcastU16(ushort v) { return v256_setall_u16(v); }
   135	inline RowS16 rowLdS16(const short* p) { return v256_load(p); }
   136	inline RowS32 rowLdS32(const int* p) { return v256_load(p); }
   137	inline RowU8 rowLdU8(const uchar* p) { return v256_load(p); }
   138	inline RowU16 rowLdExpandU8(const uchar* p) { return v256_load_expand(p); }
   139	inline RowU16 rowBcastU64AsU16(uint64 v) { return v_reinterpret_as_u16(v256_setall_u64(v)); }
   140	inline RowS32 rowPrefixS32(RowS32 v)
   141	{
   142	    v = v_add(v, v_rotate_left<1>(v));
   143	    v = v_add(v, v_rotate_left<2>(v));
   144	    v = v_add(v, v_rotate_left<4>(v));
   145	    return v;
   146	}
   147	// Per-channel prefix over 4 interleaved channels (4 pixels per vector).
   148	inline RowU16 rowPrefixCn4U16(RowU16 v)
   149	{
   150	    v = v_add_wrap(v, v_rotate_left<4>(v));
   151	    v = v_add_wrap(v, v_rotate_left<8>(v));
   152	    return v;
   153	}
   154	inline RowU16 rowPrefixU16(RowU16 v)
   155	{
   156	    v = v_add_wrap(v, v_rotate_left<1>(v));
   157	    v = v_add_wrap(v, v_rotate_left<2>(v));
   158	    v = v_add_wrap(v, v_rotate_left<4>(v));
   159	    v = v_add_wrap(v, v_rotate_left<8>(v));
   160	    return v;
   161	}
   162	#else
   163	typedef v_int32x4 RowS32;
   164	typedef v_uint32x4 RowU32;
   165	typedef v_int16x8 RowS16;
   166	typedef v_uint16x8 RowU16;
   167	typedef v_uint8x16 RowU8;
   168	enum { kRowS32 = 4, kRowS16 = 8, kRowU8 = 16 };
   169	inline RowS32 rowBcastS32(int v) { return v_setall_s32(v); }
   170	inline RowU16 rowBcastU16(ushort v) { return v_setall_u16(v); }
   171	inline RowS16 rowLdS16(const short* p) { return v_load(p); }
   172	inline RowS32 rowLdS32(const int* p) { return v_load(p); }
   173	inline RowU8 rowLdU8(const uchar* p) { return v_load(p); }
   174	inline RowU16 rowLdExpandU8(const uchar* p) { return v_load_expand(p); }
   175	inline RowU16 rowBcastU64AsU16(uint64 v) { return v_reinterpret_as_u16(v_setall_u64(v)); }
   176	inline RowS32 rowPrefixS32(RowS32 v)
   177	{
   178	    v = v_add(v, v_rotate_left<1>(v));
   179	    v = v_add(v, v_rotate_left<2>(v));
   180	    return v;
   181	}
   182	inline RowU16 rowPrefixCn4U16(RowU16 v)
   183	{
   184	    return v_add_wrap(v, v_rotate_left<4>(v));
   185	}
   186	inline RowU16 rowPrefixU16(RowU16 v)
   187	{
   188	    v = v_add_wrap(v, v_rotate_left<1>(v));
   189	    v = v_add_wrap(v, v_rotate_left<2>(v));
   190	    v = v_add_wrap(v, v_rotate_left<4>(v));
   191	    return v;
   192	}
   193	#endif
   194	
   195	// The running sum is kept broadcast in `carry`. Each block's prefix does not
   196	// depend on it, so the only loop-carried operation is one vector add.
   197	inline RowS32 rowFoldS32(RowS32 delta, RowS32& carry)
   198	{
   199	    RowS32 p = rowPrefixS32(delta);
   200	    RowS32 d = v_add(p, carry);
   201	    carry = v_add(carry, v_broadcast_element<kRowS32 - 1>(p));
   202	    return d;
   203	}
   204	
   205	inline RowU16 rowFoldU16(RowU16 delta, RowU16& carry)
   206	{
   207	    RowU16 p = rowPrefixU16(delta);
   208	    RowU16 d = v_add_wrap(p, carry);
   209	    carry = v_add_wrap(carry, rowBcastU16(v_extract_highest(p)));
   210	    return d;
   211	}
   212	
   213	inline void rowExpand16(const short* p, RowS32& lo, RowS32& hi)
   214	{
   215	    RowS16 v = rowLdS16(p);
   216	    v_expand(v, lo, hi);
   217	}
   218	
   219	// 8-bit deltas: a 16-lane prefix stays within +-4080, so the scan runs in
   220	// 16-bit lanes and is widened once.
   221	inline void rowFoldU8S32(RowU16 neu, RowU16 old, RowS32& carry, RowS32& lo, RowS32& hi)
   222	{
   223	    RowS16 p = v_reinterpret_as_s16(rowPrefixU16(v_sub_wrap(neu, old)));
   224	    RowS32 plo, phi;
   225	    v_expand(p, plo, phi);
   226	    lo = v_add(plo, carry);
   227	    hi = v_add(phi, carry);
   228	    carry = v_add(carry, v_broadcast_element<kRowS32 - 1>(phi));
   229	}
   230	
   231	inline void rowStoreU16AsS32(RowU16 neu, RowU16 old, RowS32& carry, int* dst)
   232	{
   233	    RowS32 lo, hi;
   234	    rowFoldU8S32(neu, old, carry, lo, hi);
   235	    v_store(dst, lo);
   236	    v_store(dst + kRowS32, hi);
   237	}
   238	
   239	inline void rowWidenU8(const uchar* p, RowU16& lo, RowU16& hi)
   240	{
   241	    v_expand(rowLdU8(p), lo, hi);
   242	}
   243	
   244	// Per (T, ST) pair: the running-sum carry, the source elements consumed per
   245	// vector block, and the block itself (load and widen, then fold into the carry).
   246	template<typename T, typename ST> struct RowSlideCn1Ops;
   247	
   248	template<> struct RowSlideCn1Ops<short, int>
   249	{
   250	    typedef RowS32 Carry;
   251	    enum { step = kRowS16 };
   252	    static Carry bcast(int v) { return rowBcastS32(v); }
   253	    static void block(const short* sn, const short* so, Carry& c, int* D)
   254	    {
   255	        RowS32 nlo, nhi, olo, ohi;
   256	        rowExpand16(sn, nlo, nhi);
   257	        rowExpand16(so, olo, ohi);
   258	        v_store(D, rowFoldS32(v_sub(nlo, olo), c));
   259	        v_store(D + kRowS32, rowFoldS32(v_sub(nhi, ohi), c));
   260	    }
   261	};
   262	
   263	template<> struct RowSlideCn1Ops<int, int>
   264	{
   265	    typedef RowS32 Carry;
   266	    enum { step = kRowS32 };
   267	    static Carry bcast(int v) { return rowBcastS32(v); }
   268	    static void block(const int* sn, const int* so, Carry& c, int* D)
   269	    {
   270	        v_store(D, rowFoldS32(v_sub(rowLdS32(sn), rowLdS32(so)), c));
   271	    }
   272	};
   273	
   274	template<> struct RowSlideCn1Ops<uchar, ushort>
   275	{
   276	    typedef RowU16 Carry;
   277	    enum { step = kRowU8 };
   278	    static Carry bcast(ushort v) { return rowBcastU16(v); }
   279	    static void block(const uchar* sn, const uchar* so, Carry& c, ushort* D)
   280	    {
   281	        RowU16 nlo, nhi, olo, ohi;
   282	        rowWidenU8(sn, nlo, nhi);
   283	        rowWidenU8(so, olo, ohi);
   284	        v_store(D, rowFoldU16(v_sub_wrap(nlo, olo), c));
   285	        v_store(D + kRowS16, rowFoldU16(v_sub_wrap(nhi, ohi), c));
   286	    }
   287	};
   288	
   289	template<> struct RowSlideCn1Ops<uchar, int>
   290	{
   291	    typedef RowS32 Carry;
   292	    enum { step = kRowU8 };
   293	    static Carry bcast(int v) { return rowBcastS32(v); }
   294	    static void block(const uchar* sn, const uchar* so, Carry& c, int* D)
   295	    {
   296	        RowU16 nlo, nhi, olo, ohi;
   297	        rowWidenU8(sn, nlo, nhi);
   298	        rowWidenU8(so, olo, ohi);
   299	        rowStoreU16AsS32(nlo, olo, c, D);
   300	        rowStoreU16AsS32(nhi, ohi, c, D + kRowS16);
   301	    }
   302	};
   303	
   304	template<typename T, typename ST>
   305	inline void rowSlideCn1(const T* s, ST* D, int len, int kcn)
   306	{
   307	    typedef RowSlideCn1Ops<T, ST> Ops;
   308	    ST sum = 0;
   309	    for( int i = 0; i < kcn; i++ )
   310	        sum += (ST)s[i];
   311	    D[0] = sum;
   312	    const int n = len - 1;
   313	    int j = 0;
   314	    typename Ops::Carry c = Ops::bcast(sum);
   315	    for( ; j + Ops::step <= n; j += Ops::step )
   316	        Ops::block(s + j + kcn, s + j, c, D + j + 1);
   317	    sum = v_get0(c);
   318	    for( ; j < n; j++ )
   319	    {
   320	        sum += (ST)s[j + kcn] - (ST)s[j];
   321	        D[j + 1] = sum;
   322	    }
   323	}
   324	
   325	// 3 interleaved 8-bit channels: one fold-and-store per half of the widened block.
   326	template<typename ST> struct RowSlideCn3Ops;
   327	
   328	template<> struct RowSlideCn3Ops<ushort>
   329	{
   330	    typedef RowU16 Carry;
   331	    static Carry bcast(ushort v) { return rowBcastU16(v); }
   332	    static void foldStore(RowU16 na, RowU16 oa, RowU16 nb, RowU16 ob, RowU16 nc, RowU16 oc,
   333	                          Carry& c0, Carry& c1, Carry& c2, ushort* D)
   334	    {
   335	        RowU16 da = rowFoldU16(v_sub_wrap(na, oa), c0);
   336	        RowU16 db = rowFoldU16(v_sub_wrap(nb, ob), c1);
   337	        RowU16 dc = rowFoldU16(v_sub_wrap(nc, oc), c2);
   338	        v_store_interleave(D, da, db, dc);
   339	    }
   340	};
   341	
   342	template<> struct RowSlideCn3Ops<int>
   343	{
   344	    typedef RowS32 Carry;
   345	    static Carry bcast(int v) { return rowBcastS32(v); }
   346	    static void foldStore(RowU16 na, RowU16 oa, RowU16 nb, RowU16 ob, RowU16 nc, RowU16 oc,
   347	                          Carry& c0, Carry& c1, Carry& c2, int* D)
   348	    {
   349	        RowS32 a0, a1, b0, b1, d0, d1;
   350	        rowFoldU8S32(na, oa, c0, a0, a1);
   351	        rowFoldU8S32(nb, ob, c1, b0, b1);
   352	        rowFoldU8S32(nc, oc, c2, d0, d1);
   353	        v_store_interleave(D, a0, b0, d0);
   354	        v_store_interleave(D + kRowS32 * 3, a1, b1, d1);
   355	    }
   356	};
   357	
   358	template<typename ST>
   359	inline void rowSlideCn3U8(const uchar* s, ST* D, int len, int kcn)
   360	{
   361	    typedef RowSlideCn3Ops<ST> Ops;
   362	    ST s0 = 0, s1 = 0, s2 = 0;
   363	    for( int i = 0; i < kcn; i += 3 )
   364	    {
   365	        s0 += (ST)s[i]; s1 += (ST)s[i + 1]; s2 += (ST)s[i + 2];
   366	    }
   367	    D[0] = s0; D[1] = s1; D[2] = s2;
   368	    const int n = len / 3 - 1;
   369	    int j = 0;
   370	    typename Ops::Carry c0 = Ops::bcast(s0), c1 = Ops::bcast(s1), c2 = Ops::bcast(s2);
   371	    for( ; j + kRowU8 <= n; j += kRowU8 )
   372	    {
   373	        RowU8 a, b, c, oa, ob, oc;
   374	        v_load_deinterleave(s + j * 3 + kcn, a, b, c);
   375	        v_load_deinterleave(s + j * 3, oa, ob, oc);
   376	        RowU16 alo, ahi, blo, bhi, clo, chi, oalo, oahi, oblo, obhi, oclo, ochi;
   377	        v_expand(a, alo, ahi); v_expand(b, blo, bhi); v_expand(c, clo, chi);
   378	        v_expand(oa, oalo, oahi); v_expand(ob, oblo, obhi); v_expand(oc, oclo, ochi);
   379	        Ops::foldStore(alo, oalo, blo, oblo, clo, oclo, c0, c1, c2, D + (j + 1) * 3);
   380	        Ops::foldStore(ahi, oahi, bhi, obhi, chi, ochi, c0, c1, c2, D + (j + 1 + kRowS16) * 3);
   381	    }
   382	    s0 = v_get0(c0); s1 = v_get0(c1); s2 = v_get0(c2);
   383	    for( ; j < n; j++ )
   384	    {
   385	        int i = j * 3;
   386	        s0 += (ST)s[i + kcn] - (ST)s[i];
   387	        s1 += (ST)s[i + kcn + 1] - (ST)s[i + 1];
   388	        s2 += (ST)s[i + kcn + 2] - (ST)s[i + 2];
   389	        D[i + 3] = s0; D[i + 4] = s1; D[i + 5] = s2;
   390	    }
   391	}
   392	
   393	// Channels stay interleaved: one pixel is 4 ushort lanes, so the per-channel
   394	// prefix is a scan with stride 4 and the carry is the last pixel broadcast as
   395	// one 64-bit lane.
   396	inline void rowSlideCn4U8U16(const uchar* s, ushort* D, int len, int kcn)
   397	{
   398	    ushort s0 = 0, s1 = 0, s2 = 0, s3 = 0;
   399	    for( int i = 0; i < kcn; i += 4 )
   400	    {
   401	        s0 += (ushort)s[i]; s1 += (ushort)s[i + 1];
   402	        s2 += (ushort)s[i + 2]; s3 += (ushort)s[i + 3];
   403	    }
   404	    D[0] = s0; D[1] = s1; D[2] = s2; D[3] = s3;
   405	    const int n = len - 4;
   406	    int i = 0;
   407	    const ushort initialCarry[4] = { s0, s1, s2, s3 };
   408	    uint64 carryBits;
   409	    memcpy(&carryBits, initialCarry, sizeof(carryBits));
   410	    RowU16 c = rowBcastU64AsU16(carryBits);
   411	    for( ; i + kRowS16 <= n; i += kRowS16 )
   412	    {
   413	        RowU16 p = rowPrefixCn4U16(v_sub_wrap(rowLdExpandU8(s + i + kcn), rowLdExpandU8(s + i)));
   414	        v_store(D + i + 4, v_add_wrap(p, c));
   415	        c = v_add_wrap(c, rowBcastU64AsU16(v_extract_highest(v_reinterpret_as_u64(p))));
   416	    }
   417	    ushort buf[kRowS16];
   418	    v_store(buf, c);
   419	    s0 = buf[0]; s1 = buf[1]; s2 = buf[2]; s3 = buf[3];
   420	    for( ; i < n; i += 4 )
   421	    {
   422	        s0 += (ushort)s[i + kcn] - (ushort)s[i];
   423	        s1 += (ushort)s[i + kcn + 1] - (ushort)s[i + 1];
   424	        s2 += (ushort)s[i + kcn + 2] - (ushort)s[i + 2];
   425	        s3 += (ushort)s[i + kcn + 3] - (ushort)s[i + 3];
   426	        D[i + 4] = s0; D[i + 5] = s1; D[i + 6] = s2; D[i + 7] = s3;
   427	    }
   428	}
   429	
   430	// The 16S/32S 1-channel scans lose to scalar on NEON (Apple M5).
   431	template<>
   432	CV_BOX_NOINLINE bool RowSumSeparableSIMD<short, int>::apply(const short* s, int* D, int len, int cn, int kcn)
   433	{
   434	#if CV_SSE2
   435	    if( cn == 1 ) { rowSlideCn1(s, D, len, kcn); return true; }
   436	#endif
   437	    if( cn == 3 ) { rowSlideScalarCn3(s, D, len, kcn); return true; }
   438	    return false;
   439	}
   440	
   441	template<>
   442	CV_BOX_NOINLINE bool RowSumSeparableSIMD<ushort, int>::apply(const ushort* s, int* D, int len, int cn, int kcn)
   443	{
   444	    if( cn == 1 ) { rowSlideScalarCn1(s, D, len, kcn); return true; }
   445	    if( cn == 3 ) { rowSlideScalarCn3(s, D, len, kcn); return true; }
   446	    return false;
   447	}
   448	
   449	template<>
   450	CV_BOX_NOINLINE bool RowSumSeparableSIMD<int, int>::apply(const int* s, int* D, int len, int cn, int kcn)
   451	{
   452	#if CV_SSE2
   453	    if( cn == 1 ) { rowSlideCn1(s, D, len, kcn); return true; }
   454	#endif
   455	    if( cn == 3 ) { rowSlideScalarCn3(s, D, len, kcn); return true; }
   456	    return false;
   457	}
   458	
   459	template<>
   460	CV_BOX_NOINLINE bool RowSumSeparableSIMD<uchar, ushort>::apply(const uchar* s, ushort* D, int len, int cn, int kcn)
   461	{
   462	    if( cn == 1 ) { rowSlideCn1(s, D, len, kcn); return true; }
   463	    if( cn == 3 ) { rowSlideCn3U8(s, D, len, kcn); return true; }
   464	    if( cn == 4 ) { rowSlideCn4U8U16(s, D, len, kcn); return true; }
   465	    return false;
   466	}
   467	
   468	template<>
   469	CV_BOX_NOINLINE bool RowSumSeparableSIMD<uchar, int>::apply(const uchar* s, int* D, int len, int cn, int kcn)
   470	{
   471	    if( cn == 1 ) { rowSlideCn1(s, D, len, kcn); return true; }
   472	    if( cn == 3 ) { rowSlideCn3U8(s, D, len, kcn); return true; }
   473	    return false;
   474	}
   475	
   476	#if CV_SIMD_64F
   477	inline v_float64 rowPrefixF64(const v_float64& a)
   478	{
   479	    v_float64 v = v_add(a, v_rotate_left<1>(a));
   480	#if CV_SIMD_WIDTH >= 32
   481	    v = v_add(v, v_rotate_left<2>(v));
   482	#endif
   483	#if CV_SIMD_WIDTH >= 64
   484	    v = v_add(v, v_rotate_left<4>(v));
   485	#endif
   486	    return v;
   487	}
   488	
   489	// Native vector width: 256-bit doubles with AVX2, 512-bit with AVX-512.
   490	inline void rowSlideCn1F32F64(const float* S, double* D, int width, int ksz_cn)
   491	{
   492	    const int VF32 = VTraits<v_float32>::vlanes();
   493	    const int VF64 = VTraits<v_float64>::vlanes();
   494	
   495	    int i = 0;
   496	    v_float64 vsum0 = vx_setzero_f64(), vsum1 = vx_setzero_f64();
   497	    for( ; i <= ksz_cn - 2*VF32; i += 2*VF32 )
   498	    {
   499	        v_float32 va = vx_load(S + i);
   500	        v_float32 vb = vx_load(S + i + VF32);
   501	        vsum0 = v_add(vsum0, v_add(v_cvt_f64(va), v_cvt_f64_high(va)));
   502	        vsum1 = v_add(vsum1, v_add(v_cvt_f64(vb), v_cvt_f64_high(vb)));
   503	    }
   504	    for( ; i <= ksz_cn - VF32; i += VF32 )
   505	    {
   506	        v_float32 v = vx_load(S + i);
   507	        vsum0 = v_add(vsum0, v_add(v_cvt_f64(v), v_cvt_f64_high(v)));
   508	    }
   509	    double s = v_reduce_sum(v_add(vsum0, vsum1));
   510	    for( ; i < ksz_cn; i++ )
   511	        s += (double)S[i];
   512	    D[0] = s;
   513	
   514	    // Both halves are scanned independently; only the final add per
   515	    // block depends on the running sum, which keeps the carried chain short.
   516	    int j = 0;
   517	    for( ; j <= width - VF32; j += VF32 )
   518	    {
   519	        v_float32 vnew = vx_load(S + j + ksz_cn);
   520	        v_float32 vold = vx_load(S + j);
   521	        v_float64 vp0 = rowPrefixF64(v_sub(v_cvt_f64(vnew), v_cvt_f64(vold)));
   522	        v_float64 vp1 = rowPrefixF64(v_sub(v_cvt_f64_high(vnew), v_cvt_f64_high(vold)));
   523	        vp1 = v_add(vp1, vx_setall_f64(v_extract_highest(vp0)));
   524	        v_float64 vc = vx_setall_f64(s);
   525	        v_store(D + j + 1, v_add(vp0, vc));
   526	        v_float64 vr1 = v_add(vp1, vc);
   527	        v_store(D + j + 1 + VF64, vr1);
   528	        s = v_extract_highest(vr1);
   529	    }
   530	    for( ; j < width; j++ )
   531	    {
   532	        s += (double)S[j + ksz_cn] - (double)S[j];
   533	        D[j + 1] = s;
   534	    }
   535	}
   536	
   537	template<>
   538	CV_BOX_NOINLINE bool RowSumSeparableSIMD<float, double>::apply(const float* s, double* D, int len, int cn, int kcn)
   539	{
   540	    if( cn == 1 ) { rowSlideCn1F32F64(s, D, len - 1, kcn); return true; }
   541	    return false;
   542	}
   543	#endif // CV_SIMD_64F
   544	#endif // CV_SIMD && !CV_SIMD_SCALABLE
   545	
   546	#undef CV_BOX_NOINLINE
   547	
   548	// 64-byte loop alignment improves performance for the 3/5-tap rows, the fused
   549	// kernels, and the column sum.
   550	#if defined(__GNUC__) && !defined(__clang__) && defined(__x86_64__)
   551	#pragma GCC push_options
   552	#pragma GCC optimize("align-loops=64")
   553	#endif
   554	template<typename T, typename ST>
   555	struct RowSum :
   556	        public BaseRowFilter
   557	{
   558	    RowSum( int _ksize, int _anchor )
   559	    {
   560	        ksize = _ksize;
   561	        anchor = _anchor;
   562	    }
   563	
   564	    bool isStateless() const CV_OVERRIDE { return true; }
   565	
   566	    virtual void operator()(const uchar* src, uchar* dst, int width, int cn) CV_OVERRIDE
   567	    {
   568	        CV_INSTRUMENT_REGION();
   569	
   570	        const T* s = (const T*)src;
   571	        ST* D = (ST*)dst;
   572	        int i = 0, k, kcn = ksize*cn;
   573	
   574	        int len = width*cn;
   575	        if( ksize == 3 )
   576	        {
   577	            for(i = 0; i < len ; i++ )
   578	            {
   579	                D[i] = (ST)s[i] + (ST)s[i+cn] + (ST)s[i+cn*2];
   580	            }
   581	        }
   582	        else if( ksize == 5 )
   583	        {
   584	            for(i = 0; i < len ; i++ )
   585	            {
   586	                D[i] = (ST)s[i] + (ST)s[i+cn] + (ST)s[i+cn*2] + (ST)s[i + cn*3] + (ST)s[i + cn*4];
   587	            }
   588	        }
   589	        else if( (cn == 1 || cn == 3 || cn == 4) &&
   590	                 RowSumSeparableSIMD<T, ST>::apply(s, D, len, cn, kcn) )
   591	        {
   592	        }
   593	        else if( cn == 1 )
   594	            rowSlideScalarCn1(s, D, len, kcn);
   595	        else if( cn == 3 )
   596	            rowSlideScalarCn3(s, D, len, kcn);
   597	        else if( cn == 4 )
   598	        {
   599	            ST s0 = 0, s1 = 0, s2 = 0, s3 = 0;
   600	            for( i = 0; i < kcn; i += 4 )
   601	            {
   602	                s0 += (ST)s[i];
   603	                s1 += (ST)s[i+1];
   604	                s2 += (ST)s[i+2];
   605	                s3 += (ST)s[i+3];
   606	            }
   607	            D[0] = s0;
   608	            D[1] = s1;
   609	            D[2] = s2;
   610	            D[3] = s3;
   611	            for( i = 0; i < len-cn; i += 4 )
   612	            {
   613	                s0 += (ST)s[i + kcn] - (ST)s[i];
   614	                s1 += (ST)s[i + kcn + 1] - (ST)s[i + 1];
   615	                s2 += (ST)s[i + kcn + 2] - (ST)s[i + 2];
   616	                s3 += (ST)s[i + kcn + 3] - (ST)s[i + 3];
   617	                D[i+4] = s0;
   618	                D[i+5] = s1;
   619	                D[i+6] = s2;
   620	                D[i+7] = s3;
   621	            }
   622	        }
   623	        else
   624	        {
   625	            for( k = 0; k < cn; k++, s++, D++ )
   626	            {
   627	                ST sum = 0;
   628	                for( i = 0; i < kcn; i += cn )
   629	                {
   630	                    sum += (ST)s[i];
   631	                }
   632	                D[0] = sum;
   633	
   634	                for( i = 0; i < len-cn; i += cn )
   635	                {
   636	                    sum += (ST)s[i + kcn] - (ST)s[i];
   637	                    D[i+cn] = sum;
   638	                }
   639	
   640	            }
   641	
   642	        }
   643	    }
   644	};
   645	
   646	enum { SKIP_SCALING = 0, APPLY_SCALING = 1 };
   647	#include "box_filter_2d.simd.hpp"
   648	
   649	#if (CV_SIMD || CV_SIMD_SCALABLE)
   650	struct ColumnSumVx
   651	{
   652	    typedef v_int32 vi;
   653	    typedef v_float32 vf;
   654	    typedef v_uint16 vu16;
   655	    typedef v_uint32 vu32;
   656	    static inline vi ld( const int* p ) { return vx_load(p); }
   657	    static inline vu16 ld( const ushort* p ) { return vx_load(p); }
   658	    static inline vf setf( float v ) { return vx_setall_f32(v); }
   659	    static inline vu16 setu16( ushort v ) { return vx_setall_u16(v); }
   660	    static inline vu32 setu32( unsigned v ) { return vx_setall_u32(v); }
   661	};
   662	
   663	#if !CV_SIMD_SCALABLE && CV_SIMD_WIDTH > 16
   664	struct ColumnSumV4
   665	{
   666	    typedef v_int32x4 vi;
   667	    typedef v_float32x4 vf;
   668	    typedef v_uint16x8 vu16;
   669	    typedef v_uint32x4 vu32;
   670	    static inline vi ld( const int* p ) { return v_load(p); }
   671	    static inline vu16 ld( const ushort* p ) { return v_load(p); }
   672	    static inline vf setf( float v ) { return v_setall_f32(v); }
   673	    static inline vu16 setu16( ushort v ) { return v_setall_u16(v); }
   674	    static inline vu32 setu32( unsigned v ) { return v_setall_u32(v); }
   675	};
   676	#endif
   677	
   678	// Converts a window sum (int32 lanes) into the value written to D.
   679	struct ColumnSumNoScale
   680	{
   681	    template<typename VI, typename VF> static inline VI apply( const VI& s, const VF& ) { return s; }
   682	};
   683	struct ColumnSumMulRound
   684	{
   685	    template<typename VI, typename VF> static inline VI apply( const VI& s, const VF& vs ) { return v_round(v_mul(v_cvt_f32(s), vs)); }
   686	};
   687	struct ColumnSumCvtF
   688	{
   689	    template<typename VI, typename VF> static inline VF apply( const VI& s, const VF& ) { return v_cvt_f32(s); }
   690	};
   691	struct ColumnSumMulF
   692	{
   693	    template<typename VI, typename VF> static inline VF apply( const VI& s, const VF& vs ) { return v_mul(v_cvt_f32(s), vs); }
   694	};
   695	
   696	template<int SCALE_T, typename T> struct ColumnSumScale { typedef ColumnSumMulRound type; };
   697	template<typename T> struct ColumnSumScale<SKIP_SCALING, T> { typedef ColumnSumNoScale type; };
   698	template<> struct ColumnSumScale<APPLY_SCALING, float> { typedef ColumnSumMulF type; };
   699	template<> struct ColumnSumScale<SKIP_SCALING, float> { typedef ColumnSumCvtF type; };
   700	
   701	// How converted vectors are stored to D: narrowing types consume two int32 vectors per store.
   702	template<typename T> struct ColumnSumPack
   703	{
   704	    enum { nvec = 1 };
   705	    template<typename V> static inline void store( T* D, const V& a ) { v_store(D, a); }
   706	};
   707	template<> struct ColumnSumPack<uchar>
   708	{
   709	    enum { nvec = 2 };
   710	    template<typename VI> static inline void store( uchar* D, const VI& a, const VI& b )
   711	    { v_pack_store(D, v_pack(v_reinterpret_as_u32(a), v_reinterpret_as_u32(b))); }
   712	};
   713	template<> struct ColumnSumPack<ushort>
   714	{
   715	    enum { nvec = 2 };
   716	    template<typename VI> static inline void store( ushort* D, const VI& a, const VI& b )
   717	    { v_store(D, v_pack(v_reinterpret_as_u32(a), v_reinterpret_as_u32(b))); }
   718	};
   719	template<> struct ColumnSumPack<short>
   720	{
   721	    enum { nvec = 2 };
   722	    template<typename VI> static inline void store( short* D, const VI& a, const VI& b )
   723	    { v_store(D, v_pack(a, b)); }
   724	};
   725	
   726	template<class W>
   727	inline int columnAccumulateLoop( int* SUM, const int* Sp, int i, int width )
   728	{
   729	    const int vl = VTraits<typename W::vi>::vlanes();
   730	    for( ; i <= width - vl; i += vl )
   731	        v_store(SUM + i, v_add(W::ld(SUM + i), W::ld(Sp + i)));
   732	    return i;
   733	}
   734	
   735	template<class W>
   736	inline int columnAccumulateLoop( ushort* SUM, const ushort* Sp, int i, int width )
   737	{
   738	    const int vl = VTraits<typename W::vu16>::vlanes();
   739	    for( ; i <= width - vl; i += vl )
   740	        v_store(SUM + i, v_add(W::ld(SUM + i), W::ld(Sp + i)));
   741	    return i;
   742	}
   743	
   744	template<typename ST>
   745	inline int columnAccumulate( ST* SUM, const ST* Sp, int width )
   746	{
   747	    int i = columnAccumulateLoop<ColumnSumVx>(SUM, Sp, 0, width);
   748	#if !CV_SIMD_SCALABLE && CV_SIMD_WIDTH > 16
   749	    i = columnAccumulateLoop<ColumnSumV4>(SUM, Sp, i, width);
   750	#endif
   751	    return i;
   752	}
   753	
   754	template<class W, class Scale, typename T>
   755	inline int columnSumRowLoop( const int* Sp, const int* Sm, int* SUM, T* D, int i, int width,
   756	                             float scale, std::integral_constant<int, 1> )
   757	{
   758	    typedef typename W::vi VI;
   759	    const int vl = VTraits<VI>::vlanes();
   760	    const typename W::vf vs = W::setf(scale);
   761	    for( ; i <= width - vl; i += vl )
   762	    {
   763	        VI s0 = v_add(W::ld(SUM + i), W::ld(Sp + i));
   764	        ColumnSumPack<T>::store(D + i, Scale::apply(s0, vs));
   765	        v_store(SUM + i, v_sub(s0, W::ld(Sm + i)));
   766	    }
   767	    return i;
   768	}
   769	
   770	template<class W, class Scale, typename T>
   771	inline int columnSumRowLoop( const int* Sp, const int* Sm, int* SUM, T* D, int i, int width,
   772	                             float scale, std::integral_constant<int, 2> )
   773	{
   774	    typedef typename W::vi VI;
   775	    const int vl = VTraits<VI>::vlanes();
   776	    const typename W::vf vs = W::setf(scale);
   777	    for( ; i <= width - 2*vl; i += 2*vl )
   778	    {
   779	        VI s0 = v_add(W::ld(SUM + i), W::ld(Sp + i));
   780	        VI s1 = v_add(W::ld(SUM + i + vl), W::ld(Sp + i + vl));
   781	        ColumnSumPack<T>::store(D + i, Scale::apply(s0, vs), Scale::apply(s1, vs));
   782	        v_store(SUM + i, v_sub(s0, W::ld(Sm + i)));
   783	        v_store(SUM + i + vl, v_sub(s1, W::ld(Sm + i + vl)));
   784	    }
   785	    return i;
   786	}
   787	
   788	template<class Scale, typename T>
   789	inline int columnSumRow( const int* Sp, const int* Sm, int* SUM, T* D, int width, float scale )
   790	{
   791	    std::integral_constant<int, ColumnSumPack<T>::nvec> nvec;
   792	    int i = columnSumRowLoop<ColumnSumVx, Scale>(Sp, Sm, SUM, D, 0, width, scale, nvec);
   793	#if !CV_SIMD_SCALABLE && CV_SIMD_WIDTH > 16
   794	    i = columnSumRowLoop<ColumnSumV4, Scale>(Sp, Sm, SUM, D, i, width, scale, nvec);
   795	#endif
   796	    return i;
   797	}
   798	
   799	// ushort sums of 8u rows, divided with the fixed-point (s + delta)*divScale >> SHIFT.
   800	template<class W, int SHIFT>
   801	inline int columnSumRowLoopU16( const ushort* Sp, const ushort* Sm, ushort* SUM, uchar* D, int i, int width,
   802	                                int ds, int dd )
   803	{
   804	    typedef typename W::vu16 VU16;
   805	    typedef typename W::vu32 VU32;
   806	    const int vl = VTraits<VU16>::vlanes();
   807	    const VU32 _ds4 = W::setu32((unsigned)ds);
   808	    const VU16 _dd8 = W::setu16((ushort)dd);
   809	    for( ; i <= width - 2*vl; i += 2*vl )
   810	    {
   811	        VU16 _sm0 = W::ld(Sm + i);
   812	        VU16 _sm1 = W::ld(Sm + i + vl);
   813	
   814	        VU16 _s0 = v_add_wrap(W::ld(SUM + i), W::ld(Sp + i));
   815	        VU16 _s1 = v_add_wrap(W::ld(SUM + i + vl), W::ld(Sp + i + vl));
   816	
   817	        VU32 _s00, _s01, _s10, _s11;
   818	
   819	        v_expand(v_add(_s0, _dd8), _s00, _s01);
   820	        v_expand(v_add(_s1, _dd8), _s10, _s11);
   821	
   822	        _s00 = v_shr<SHIFT>(v_mul(_s00, _ds4));
   823	        _s01 = v_shr<SHIFT>(v_mul(_s01, _ds4));
   824	        _s10 = v_shr<SHIFT>(v_mul(_s10, _ds4));
   825	        _s11 = v_shr<SHIFT>(v_mul(_s11, _ds4));
   826	
   827	        _s0 = v_sub_wrap(_s0, _sm0);
   828	        _s1 = v_sub_wrap(_s1, _sm1);
   829	
   830	        v_store(D + i, v_pack_u(v_pack(v_reinterpret_as_s32(_s00), v_reinterpret_as_s32(_s01)),
   831	                                v_pack(v_reinterpret_as_s32(_s10), v_reinterpret_as_s32(_s11))));
   832	        v_store(SUM + i, _s0);
   833	        v_store(SUM + i + vl, _s1);
   834	    }
   835	    return i;
   836	}
   837	#endif // CV_SIMD || CV_SIMD_SCALABLE
   838	
   839	// Per (ST, T) pieces of ColumnSum: the vector part of the initial accumulation and of each
   840	// output row (both return the first unprocessed index), and the scalar remainder of a row.
   841	template<int SCALE_T, typename ST, typename T>
   842	struct ColumnSumOps
   843	{
   844	    explicit ColumnSumOps( double _scale ) : scale(_scale) {}
   845	
   846	    int accumulate( ST*, const ST*, int ) const { return 0; }
   847	    int vecRow( const ST*, const ST*, ST*, T*, int ) const { return 0; }
   848	
   849	    void scalarRow( const ST* Sp, const ST* Sm, ST* SUM, T* D, int i, int width ) const
   850	    {
   851	        double _scale = scale;
   852	        if( SCALE_T == APPLY_SCALING )
   853	        {
   854	            for( ; i <= width - 2; i += 2 )
   855	            {
   856	                ST s0 = SUM[i] + Sp[i], s1 = SUM[i+1] + Sp[i+1];
   857	                D[i] = saturate_cast<T>(s0*_scale);
   858	                D[i+1] = saturate_cast<T>(s1*_scale);
   859	                s0 -= Sm[i]; s1 -= Sm[i+1];
   860	                SUM[i] = s0; SUM[i+1] = s1;
   861	            }
   862	        }
   863	        else
   864	        {
   865	            for( ; i <= width - 2; i += 2 )
   866	            {
   867	                ST s0 = SUM[i] + Sp[i], s1 = SUM[i+1] + Sp[i+1];
   868	                D[i] = saturate_cast<T>(s0);
   869	                D[i+1] = saturate_cast<T>(s1);
   870	                s0 -= Sm[i]; s1 -= Sm[i+1];
   871	                SUM[i] = s0; SUM[i+1] = s1;
   872	            }
   873	        }
   874	        for( ; i < width; i++ )
   875	        {
   876	            ST s0 = SUM[i] + Sp[i];
   877	            D[i] = SCALE_T == APPLY_SCALING ? saturate_cast<T>(s0*_scale) : saturate_cast<T>(s0);
   878	            SUM[i] = s0 - Sm[i];
   879	        }
   880	    }
   881	
   882	    double scale;
   883	};
   884	
   885	template<int SCALE_T, typename T>
   886	struct ColumnSumOpsS32
   887	{
   888	    explicit ColumnSumOpsS32( double _scale ) : scale(_scale) {}
   889	
   890	    T cast( int v ) const
   891	    {
   892	        return SCALE_T == APPLY_SCALING ? saturate_cast<T>(v*scale) : saturate_cast<T>(v);
   893	    }
   894	
   895	    int accumulate( int* SUM, const int* Sp, int width ) const
   896	    {
   897	#if (CV_SIMD || CV_SIMD_SCALABLE)
   898	        return columnAccumulate(SUM, Sp, width);
   899	#else
   900	        CV_UNUSED(SUM); CV_UNUSED(Sp); CV_UNUSED(width);
   901	        return 0;
   902	#endif
   903	    }
   904	
   905	    int vecRow( const int* Sp, const int* Sm, int* SUM, T* D, int width ) const
   906	    {
   907	#if (CV_SIMD || CV_SIMD_SCALABLE)
   908	        return columnSumRow<typename ColumnSumScale<SCALE_T, T>::type>(Sp, Sm, SUM, D, width, (float)scale);
   909	#else
   910	        CV_UNUSED(Sp); CV_UNUSED(Sm); CV_UNUSED(SUM); CV_UNUSED(D); CV_UNUSED(width);
   911	        return 0;
   912	#endif
   913	    }
   914	
   915	    void scalarRow( const int* Sp, const int* Sm, int* SUM, T* D, int i, int width ) const
   916	    {
   917	        for( ; i < width; i++ )
   918	        {
   919	            int s0 = SUM[i] + Sp[i];
   920	            D[i] = cast(s0);
   921	            SUM[i] = s0 - Sm[i];
   922	        }
   923	    }
   924	
   925	    double scale;
   926	};
   927	
   928	template<int SCALE_T> struct ColumnSumOps<SCALE_T, int, uchar> : ColumnSumOpsS32<SCALE_T, uchar>
   929	{ explicit ColumnSumOps( double _scale ) : ColumnSumOpsS32<SCALE_T, uchar>(_scale) {} };
   930	template<int SCALE_T> struct ColumnSumOps<SCALE_T, int, ushort> : ColumnSumOpsS32<SCALE_T, ushort>
   931	{ explicit ColumnSumOps( double _scale ) : ColumnSumOpsS32<SCALE_T, ushort>(_scale) {} };
   932	template<int SCALE_T> struct ColumnSumOps<SCALE_T, int, short> : ColumnSumOpsS32<SCALE_T, short>
   933	{ explicit ColumnSumOps( double _scale ) : ColumnSumOpsS32<SCALE_T, short>(_scale) {} };
   934	#if CV_SIMD_SCALABLE
   935	// The unscaled int -> short vector loop crashes GCC 13 on RISC-V (see #24166).
   936	template<> struct ColumnSumOps<SKIP_SCALING, int, short> : ColumnSumOpsS32<SKIP_SCALING, short>
   937	{
   938	    explicit ColumnSumOps( double _scale ) : ColumnSumOpsS32<SKIP_SCALING, short>(_scale) {}
   939	    int vecRow( const int*, const int*, int*, short*, int ) const { return 0; }
   940	};
   941	#endif
   942	template<int SCALE_T> struct ColumnSumOps<SCALE_T, int, int> : ColumnSumOpsS32<SCALE_T, int>
   943	{ explicit ColumnSumOps( double _scale ) : ColumnSumOpsS32<SCALE_T, int>(_scale) {} };
   944	template<int SCALE_T> struct ColumnSumOps<SCALE_T, int, float> : ColumnSumOpsS32<SCALE_T, float>
   945	{ explicit ColumnSumOps( double _scale ) : ColumnSumOpsS32<SCALE_T, float>(_scale) {} };
   946	
   947	template<>
   948	struct ColumnSumOps<APPLY_SCALING, ushort, uchar>
   949	{
   950	    enum { SHIFT = 23 };
   951	
   952	    explicit ColumnSumOps( double scale ) : divDelta(0), divScale(1)
   953	    {
   954	        if( scale != 1 )
   955	        {
   956	            int d = cvRound(1./scale);
   957	            double scalef = ((double)(1 << SHIFT))/d;
   958	            divScale = cvFloor(scalef);
   959	            scalef -= divScale;
   960	            divDelta = d/2;
   961	            if( scalef < 0.5 )
   962	                divDelta++;
   963	            else
   964	                divScale++;
   965	        }
   966	    }
   967	
   968	    int accumulate( ushort* SUM, const ushort* Sp, int width ) const
   969	    {
   970	#if (CV_SIMD || CV_SIMD_SCALABLE)
   971	        return columnAccumulate(SUM, Sp, width);
   972	#else
   973	        CV_UNUSED(SUM); CV_UNUSED(Sp); CV_UNUSED(width);
   974	        return 0;
   975	#endif
   976	    }
   977	
   978	    int vecRow( const ushort* Sp, const ushort* Sm, ushort* SUM, uchar* D, int width ) const
   979	    {
   980	#if (CV_SIMD || CV_SIMD_SCALABLE)
   981	        int i = columnSumRowLoopU16<ColumnSumVx, SHIFT>(Sp, Sm, SUM, D, 0, width, divScale, divDelta);
   982	#if !CV_SIMD_SCALABLE && CV_SIMD_WIDTH > 16
   983	        i = columnSumRowLoopU16<ColumnSumV4, SHIFT>(Sp, Sm, SUM, D, i, width, divScale, divDelta);
   984	#endif
   985	        return i;
   986	#else
   987	        CV_UNUSED(Sp); CV_UNUSED(Sm); CV_UNUSED(SUM); CV_UNUSED(D); CV_UNUSED(width);
   988	        return 0;
   989	#endif
   990	    }
   991	
   992	    void scalarRow( const ushort* Sp, const ushort* Sm, ushort* SUM, uchar* D, int i, int width ) const
   993	    {
   994	        const int ds = divScale;
   995	        const int dd = divDelta;
   996	        for( ; i < width; i++ )
   997	        {
   998	            int s0 = SUM[i] + Sp[i];
   999	            D[i] = (uchar)((s0 + dd)*ds >> SHIFT);
  1000	            SUM[i] = (ushort)(s0 - Sm[i]);
  1001	        }
  1002	    }
  1003	
  1004	    int divDelta;
  1005	    int divScale;
  1006	};
  1007	
  1008	template<int SCALE_T, typename ST, typename T>
  1009	struct ColumnSum :
  1010	        public BaseColumnFilter
  1011	{
  1012	    ColumnSum( int _ksize, int _anchor, double _scale ) :
  1013	        BaseColumnFilter(), ops(_scale)
  1014	    {
  1015	        ksize = _ksize;
  1016	        anchor = _anchor;
  1017	        sumCount = 0;
  1018	    }
  1019	
  1020	    virtual void reset() CV_OVERRIDE { sumCount = 0; }
  1021	
  1022	    virtual void operator()(const uchar** src, uchar* dst, int dststep, int count, int width) CV_OVERRIDE
  1023	    {
  1024	        CV_INSTRUMENT_REGION();
  1025	
  1026	        if( width != (int)sum.size() )
  1027	        {
  1028	            sum.resize(width);
  1029	            sumCount = 0;
  1030	        }
  1031	
  1032	        ST* SUM = &sum[0];
  1033	        if( sumCount == 0 )
  1034	        {
  1035	            memset((void*)SUM, 0, width*sizeof(ST));
  1036	            for( ; sumCount < ksize - 1; sumCount++, src++ )
  1037	            {
  1038	                const ST* Sp = (const ST*)src[0];
  1039	                int i = ops.accumulate(SUM, Sp, width);
  1040	                for( ; i < width; i++ )
  1041	                    SUM[i] += Sp[i];
  1042	            }
  1043	        }
  1044	        else
  1045	        {
  1046	            CV_Assert( sumCount == ksize-1 );
  1047	            src += ksize-1;
  1048	        }
  1049	
  1050	        for( ; count--; src++ )
  1051	        {
  1052	            const ST* Sp = (const ST*)src[0];
  1053	            const ST* Sm = (const ST*)src[1-ksize];
  1054	            T* D = (T*)dst;
  1055	
  1056	            int i = ops.vecRow(Sp, Sm, SUM, D, width);
  1057	            ops.scalarRow(Sp, Sm, SUM, D, i, width);
  1058	
  1059	            dst += dststep;
  1060	        }
  1061	    }
  1062	
  1063	    ColumnSumOps<SCALE_T, ST, T> ops;
  1064	    int sumCount;
  1065	    std::vector<ST> sum;
  1066	};
  1067	
  1068	#if defined(__GNUC__) && !defined(__clang__) && defined(__x86_64__)
  1069	#pragma GCC pop_options
  1070	#endif
  1071	
  1072	#define VEC_ALIGN CV_MALLOC_ALIGN
  1073	
  1074	template<typename ST, typename T>
  1075	inline int BlockSumBorder(const T* ref, const T* S, T* R, ST* SUM, T* D, ST** buf_ptr,
  1076	    const int *btab, int width, int i, int cn, int dx1, int dx2, int kheight, int kwidth,
  1077	    bool leftBorder, int borderLen, int borderType, double scale)
  1078	{
  1079	    int j=0, k;
  1080	    const T* Si = S+i;
  1081	    if( leftBorder )
  1082	    {
  1083	        for( k=0; k < dx1*cn; k++, j++ )
  1084	        {
  1085	            if( borderType != BORDER_CONSTANT )
  1086	                R[j] = ref[btab[k]];
  1087	            else
  1088	                R[j] = 0;
  1089	        }
  1090	        if( width >= dx1+dx2 )
  1091	        {
  1092	            for( k=0; k < (kwidth-1)*cn; k++, j++ )
  1093	            {
  1094	                R[j] = Si[k];
  1095	            }
  1096	        }
  1097	        else
  1098	        {
  1099	            int diff = dx1+dx2-width;
  1100	            for( k=0; k < (kwidth-1-diff)*cn; k++, j++ )
  1101	            {
  1102	                R[j] = Si[k];
  1103	            }
  1104	            int rem = min(diff, dx2);
  1105	            for( k=0; k < rem*cn; k++, j++ )
  1106	            {
  1107	                if( borderType != BORDER_CONSTANT )
  1108	                    R[j] = ref[btab[dx1*cn+k]];
  1109	                else
  1110	                    R[j] = 0;
  1111	            }
  1112	        }
  1113	    }
  1114	    else
  1115	    {
  1116	        for( k=0; k < borderLen+(kwidth-1-dx2)*cn; k++, j++ )
  1117	        {
  1118	            R[j] = Si[k];
  1119	        }
  1120	        for( k=0; k < dx2*cn; k++, j++ )
  1121	        {
  1122	            if( borderType != BORDER_CONSTANT )
  1123	                R[j] = ref[btab[dx1*cn+k]];
  1124	            else
  1125	                R[j] = 0;
  1126	        }
  1127	    }
  1128	
  1129	    for( j=0; j < borderLen; j++, i++ )
  1130	    {
  1131	        ST Sp = 0;
  1132	        for(k=0; k < kwidth; k++)
  1133	            Sp += (ST)R[j+k*cn];
  1134	        buf_ptr[kheight-1][i] = Sp;
  1135	        ST s0 = SUM[i] + Sp;
  1136	        D[i] = saturate_cast<T>(s0*scale);
  1137	        SUM[i] = s0 - buf_ptr[0][i];
  1138	    }
  1139	
  1140	    return i;
  1141	}
  1142	
  1143	template<typename ST, typename T>
  1144	inline void BlockSumBorderInplace(const T* ref, const T* S, T* R,
  1145	    const int *btab, int width, int cn, int dx1, int dx2, int borderType)
  1146	{
  1147	    int j=0, k;
  1148	    for( k=0; k < dx1*cn; k++, j++ )
  1149	    {
  1150	        if( borderType != BORDER_CONSTANT )
  1151	            R[j] = ref[btab[k]];
  1152	        else
  1153	            R[j] = 0;
  1154	    }
  1155	    for( k=0; k < width*cn; k++, j++ )
  1156	    {
  1157	        R[j] = S[k];
  1158	    }
  1159	    for( k=0; k < dx2*cn; k++, j++ )
  1160	    {
  1161	        if( borderType != BORDER_CONSTANT )
  1162	            R[j] = ref[btab[dx1*cn+k]];
  1163	        else
  1164	            R[j] = 0;
  1165	    }
  1166	}
  1167	
  1168	template<typename ST, typename T>
  1169	inline int BlockSumCoreRow(const T* S, ST* SUM, T* D, ST** buf_ptr, double scale,
  1170	     int widthcn, int i, int cn, int kheight, int kwidth)
  1171	{
  1172	    bool haveScale = scale != 1;
  1173	    if( haveScale )
  1174	    {
  1175	        for( ; i < widthcn; i++ )
  1176	        {
  1177	            ST Ss = 0;
  1178	            for( int k=0; k < kwidth; k++ )
  1179	                Ss += (ST)S[i+k*cn];
  1180	            buf_ptr[kheight-1][i] = Ss;
  1181	            ST s0 = SUM[i] + Ss;
  1182	            D[i] = saturate_cast<T>(s0*scale);
  1183	            SUM[i] = s0 - buf_ptr[0][i];
  1184	        }
  1185	    }
  1186	    else
  1187	    {
  1188	        for( ; i < widthcn; i++ )
  1189	        {
  1190	            ST Ss = 0;
  1191	            for( int k=0; k < kwidth; k++ )
  1192	                Ss += (ST)S[i+k*cn];
  1193	            buf_ptr[kheight-1][i] = Ss;
  1194	            ST s0 = SUM[i] + Ss;
  1195	            D[i] = saturate_cast<T>(s0);
  1196	            SUM[i] = s0 - buf_ptr[0][i];
  1197	        }
  1198	    }
  1199	    return i;
  1200	}
  1201	
  1202	template<typename ST, typename T>
  1203	inline int BlockSumCore(const T* S, ST* SUM, T* D, ST** buf_ptr, double scale,
  1204	     int widthcn, int i, int cn, int kheight, int kwidth)
  1205	{
  1206	    bool haveScale = scale != 1;
  1207	    switch(kwidth)
  1208	    {
  1209	        case 3:
  1210	            if( haveScale )
  1211	            {
  1212	                for( ; i < widthcn; i++ )
  1213	                {
  1214	                    ST Sp = (ST)S[i] + (ST)S[i+1*cn] + (ST)S[i+2*cn];
  1215	                    buf_ptr[kheight-1][i] = Sp;
  1216	                    ST s0 = SUM[i] + Sp;
  1217	                    D[i] = saturate_cast<T>(s0*scale);
  1218	                    SUM[i] = s0 - buf_ptr[0][i];
  1219	                }
  1220	            }
  1221	            else
  1222	            {
  1223	                for( ; i < widthcn; i++ )
  1224	                {
  1225	                    ST Sp = (ST)S[i] + (ST)S[i+1*cn] + (ST)S[i+2*cn];
  1226	                    buf_ptr[kheight-1][i] = Sp;
  1227	                    ST s0 = SUM[i] + Sp;
  1228	                    D[i] = saturate_cast<T>(s0);
  1229	                    SUM[i] = s0 - buf_ptr[0][i];
  1230	                }
  1231	            }
  1232	            break;
  1233	        case 5:
  1234	            if( haveScale )
  1235	            {
  1236	                for( ; i < widthcn; i++ )
  1237	                {
  1238	                    ST Sp = (ST)S[i] + (ST)S[i+1*cn] + (ST)S[i+2*cn] + (ST)S[i+3*cn] + (ST)S[i+4*cn];
  1239	                    buf_ptr[kheight-1][i] = Sp;
  1240	                    ST s0 = SUM[i] + Sp;
  1241	                    D[i] = saturate_cast<T>(s0*scale);
  1242	                    SUM[i] = s0 - buf_ptr[0][i];
  1243	                }
  1244	            }
  1245	            else
  1246	            {
  1247	                for( ; i < widthcn; i++ )
  1248	                {
  1249	                    ST Sp = (ST)S[i] + (ST)S[i+1*cn] + (ST)S[i+2*cn] + (ST)S[i+3*cn] + (ST)S[i+4*cn];
  1250	                    buf_ptr[kheight-1][i] = Sp;
  1251	                    ST s0 = SUM[i] + Sp;
  1252	                    D[i] = saturate_cast<T>(s0);
  1253	                    SUM[i] = s0 - buf_ptr[0][i];
  1254	                }
  1255	            }
  1256	            break;
  1257	        case 1:
  1258	            i = BlockSumCoreRow(S, SUM, D, buf_ptr, scale, widthcn, i, cn, kheight, 1);
  1259	            break;
  1260	        case 2:
  1261	            i = BlockSumCoreRow(S, SUM, D, buf_ptr, scale, widthcn, i, cn, kheight, 2);
  1262	            break;
  1263	        case 4:
  1264	            i = BlockSumCoreRow(S, SUM, D, buf_ptr, scale, widthcn, i, cn, kheight, 4);
  1265	            break;
  1266	        default:
  1267	            CV_Error_( cv::Error::StsNotImplemented,
  1268	                ("Unsupported kernel width (=%d)", kwidth));
  1269	            break;
  1270	    }
  1271	    return i;
  1272	}
  1273	
  1274	uchar* alignCore(uchar* ptr, int borderBytes) // align core region to VEC_ALIGN
  1275	{
  1276	    return alignPtr(ptr + borderBytes, VEC_ALIGN) - borderBytes;
  1277	}
  1278	
  1279	template<typename ST, typename T>
  1280	void blockSum(const Mat& _src, Mat& _dst, Size ksize, Point anchor, const Size &wsz,
  1281	     const Point &ofs, double scale, int borderType, int sumType)
  1282	{
  1283	    int i, j;
  1284	    cv::utils::BufferArea area, area2;
  1285	    int* borderTab = 0;
  1286	    uchar* buf = 0, *constBorder = 0;
  1287	    uchar* border = 0, *inplaceSrc = 0, *inplaceDst = 0;
  1288	    std::vector<ST*> bufPtr;
  1289	    const uchar* src = _src.ptr();
  1290	    uchar* dst = _dst.ptr();
  1291	    Size wholeSize = wsz;
  1292	    Rect roi = Rect(ofs, _src.size());
  1293	    CV_Assert( roi.x >= 0 && roi.y >= 0 && roi.width >= 0 && roi.height >= 0 &&
  1294	        roi.x + roi.width <= wholeSize.width &&
  1295	        roi.y + roi.height <= wholeSize.height );
  1296	
  1297	    size_t srcStep = _src.step;
  1298	    size_t dstStep = _dst.step;
  1299	    int srcType = _src.type();
  1300	    int cn = CV_MAT_CN(srcType);
  1301	    int sesz = (int)getElemSize(srcType);
  1302	    int besz = (int)getElemSize(sumType);
  1303	    int kwidth = ksize.width;
  1304	    int kheight = ksize.height;
  1305	    int borderLength = std::max(kwidth - 1, 1);
  1306	    int width = roi.width;
  1307	    int height = roi.height;
  1308	    int width1 = width + kwidth - 1;
  1309	    int height1 = height + kheight - 1;
  1310	    int xofs1 = std::min(roi.x, anchor.x);
  1311	    int dx1 = std::max(anchor.x - roi.x, 0);
  1312	    int dx2 = std::max(kwidth - anchor.x - 1 + roi.x + roi.width - wholeSize.width, 0);
  1313	    int dy2 = std::max(kheight - anchor.y - 1 + roi.y + roi.height - wholeSize.height, 0);
  1314	    int borderLeft = min(dx1, width)*cn;
  1315	    int bufWidth = (width1+borderLeft+VEC_ALIGN);
  1316	    int bufStep = bufWidth*besz;
  1317	
  1318	    src -= xofs1*sesz;
  1319	    area.allocate(borderTab, borderLength*cn);
  1320	    area.allocate(buf, bufWidth*(kheight+1)*besz);
  1321	    area.allocate(constBorder, bufWidth*sesz);
  1322	    area.commit();
  1323	    area.zeroFill();
  1324	
  1325	    // compute border tables
  1326	    if( dx1 > 0 || dx2 > 0 )
  1327	    {
  1328	        if( borderType != BORDER_CONSTANT )
  1329	        {
  1330	            int xofs1w = std::min(roi.x, anchor.x) - roi.x;
  1331	            int wholeWidth = wholeSize.width;
  1332	            int* btabx = borderTab;
  1333	
  1334	            for( i = 0; i < dx1; i++ )
  1335	            {
  1336	                int p0 = (borderInterpolate(i-dx1, wholeWidth, borderType) + xofs1w)*cn;
  1337	                for( j = 0; j < cn; j++ )
  1338	                    btabx[i*cn + j] = p0 + j;
  1339	            }
  1340	
  1341	            for( i = 0; i < dx2; i++ )
  1342	            {
  1343	                int p0 = (borderInterpolate(wholeWidth+i, wholeWidth, borderType) + xofs1w)*cn;
  1344	                for( j = 0; j < cn; j++ )
  1345	                    btabx[(i + dx1)*cn + j] = p0 + j;
  1346	            }
  1347	        }
  1348	    }
  1349	
  1350	
  1351	    // In place, the bottom border rows are read after dst has overwritten them, so they come from
  1352	    // a copy taken up front. The border table may point anywhere in the parent row, so copy whole rows.
  1353	    const bool inplace = _src.data == _dst.data;
  1354	    const int srcLeft = (roi.x - xofs1)*sesz;
  1355	    const int snapStep = wholeSize.width*sesz;
  1356	    area2.allocate(border, bufWidth*sesz);
  1357	    area2.allocate(inplaceDst, bufWidth*sesz);
  1358	    if( inplace && dy2 )
  1359	        area2.allocate(inplaceSrc, dy2*snapStep);
  1360	    area2.commit();
  1361	    if( inplace && dy2 && borderType != BORDER_CONSTANT )
  1362	    {
  1363	        for( int idx=0; idx < dy2; ++idx )
  1364	        {
  1365	            int rc = height1-(dy2-idx);
  1366	            int srcY = borderInterpolate(rc + roi.y - anchor.y, wholeSize.height, borderType);
  1367	            memcpy(inplaceSrc + idx*snapStep, src + (srcY-roi.y)*(ptrdiff_t)srcStep - srcLeft, snapStep);
  1368	        }
  1369	    }
  1370	
  1371	    bufPtr.resize(kheight);
  1372	
  1373	    const T *S;
  1374	    const T* ref;
  1375	    T* D;
  1376	    T* R;
  1377	    ST** buf_ptr = &bufPtr[0];
  1378	    const int *btab = borderTab;
  1379	    // out of place, the left border columns are computed separately and the core starts after them
  1380	    const int coreOfs = inplace ? 0 : borderLeft;
  1381	    T* C = (T*)alignCore(constBorder, coreOfs*sizeof(T));
  1382	    ST* SUM = (ST*)alignCore(&buf[bufStep*kheight], coreOfs*sizeof(ST));
  1383	    for( int k=0;k<kheight;k++ )
  1384	        buf_ptr[k] = (ST*)alignCore(&buf[bufStep*k], coreOfs*sizeof(ST));
  1385	
  1386	    for( int rc=0, bbi=0; rc < height1; rc++ )
  1387	    {
  1388	        int srcY = borderInterpolate(rc + roi.y - anchor.y, wholeSize.height, borderType);
  1389	        if( srcY < 0 ) // can happen only with constant border type
  1390	            ref = (const T*)(C);
  1391	        else if( inplace && rc >= height1-dy2 )
  1392	            ref = (const T*)(inplaceSrc + (rc - (height1-dy2))*snapStep + srcLeft);
  1393	        else
  1394	            ref = (const T*)(src+(srcY-roi.y)*(ptrdiff_t)srcStep);
  1395	
  1396	        S = ref;
  1397	        R = (T*)alignPtr(border, VEC_ALIGN);
  1398	        if ( rc < (kheight-1) )
  1399	            D = (T*)alignCore(inplaceDst, coreOfs*sizeof(T));
  1400	        else
  1401	            D = (T*)dst;
  1402	        for( int k=0; k < kheight; k++ )
  1403	            buf_ptr[k] = (ST*)alignCore(&buf[((bbi+k)%kheight)*bufStep], coreOfs*sizeof(ST));
  1404	
  1405	        int widthcn = width*cn;
  1406	        i=0;
  1407	        if( inplace )
  1408	        {
  1409	            BlockSumBorderInplace<ST,T>(ref, S, R, btab, width, cn, dx1, dx2, borderType);
  1410	            BlockSumCore<ST,T>(R, SUM, D, buf_ptr, scale, widthcn, i, cn, kheight, kwidth);
  1411	        }
  1412	        else
  1413	        {
  1414	            if( dx1>0 )
  1415	            {
  1416	                i = BlockSumBorder<ST,T>(ref, S, R, SUM, D, buf_ptr, btab, width, i, cn,
  1417	                        dx1, dx2, kheight, kwidth, true, borderLeft, borderType, scale);
  1418	                S-=(dx1*cn);
  1419	            }
  1420	            i = BlockSumCore<ST,T>(S, SUM, D, buf_ptr, scale, widthcn-(dx2*cn), i, cn, kheight, kwidth);
  1421	            if( i<widthcn && dx2>0 )
  1422	            {
  1423	                int border_len_right = widthcn-i;
  1424	                i = BlockSumBorder<ST,T>(ref, S, R, SUM, D, buf_ptr, btab, width, i, cn,
  1425	                        dx1, dx2, kheight, kwidth, false, border_len_right, borderType, scale);
  1426	            }
  1427	        }
  1428	
  1429	        bbi++; bbi %= kheight;
  1430	        if( rc >= (kheight-1) )
  1431	            dst += dstStep;
  1432	    }
  1433	}
  1434	
  1435	}  // namespace anon
  1436	
  1437	Ptr<BaseRowFilter> getRowSumFilter(int srcType, int sumType, int ksize, int anchor)
  1438	{
  1439	    CV_INSTRUMENT_REGION();
  1440	
  1441	    int sdepth = CV_MAT_DEPTH(srcType), ddepth = CV_MAT_DEPTH(sumType);
  1442	    CV_Assert( CV_MAT_CN(sumType) == CV_MAT_CN(srcType) );
  1443	
  1444	    if( anchor < 0 )
  1445	        anchor = ksize/2;
  1446	
  1447	    if( sdepth == CV_8U && ddepth == CV_32S )
  1448	        return makePtr<RowSum<uchar, int> >(ksize, anchor);
  1449	    if( sdepth == CV_8U && ddepth == CV_16U )
  1450	        return makePtr<RowSum<uchar, ushort> >(ksize, anchor);
  1451	    if( sdepth == CV_8U && ddepth == CV_64F )
  1452	        return makePtr<RowSum<uchar, double> >(ksize, anchor);
  1453	    if( sdepth == CV_16U && ddepth == CV_32S )
  1454	        return makePtr<RowSum<ushort, int> >(ksize, anchor);
  1455	    if( sdepth == CV_16U && ddepth == CV_64F )
  1456	        return makePtr<RowSum<ushort, double> >(ksize, anchor);
  1457	    if( sdepth == CV_16S && ddepth == CV_32S )
  1458	        return makePtr<RowSum<short, int> >(ksize, anchor);
  1459	    if( sdepth == CV_32S && ddepth == CV_32S )
  1460	        return makePtr<RowSum<int, int> >(ksize, anchor);
  1461	    if( sdepth == CV_16S && ddepth == CV_64F )
  1462	        return makePtr<RowSum<short, double> >(ksize, anchor);
  1463	    if( sdepth == CV_32F && ddepth == CV_64F )
  1464	        return makePtr<RowSum<float, double> >(ksize, anchor);
  1465	    if( sdepth == CV_64F && ddepth == CV_64F )
  1466	        return makePtr<RowSum<double, double> >(ksize, anchor);
  1467	
  1468	    CV_Error_( cv::Error::StsNotImplemented,
  1469	        ("Unsupported combination of source format (=%d), and buffer format (=%d)",
  1470	        srcType, sumType));
  1471	}
  1472	
  1473	
  1474	template<int SCALING>
  1475	static Ptr<BaseColumnFilter> makeColumnSumFilter(int sdepth, int ddepth, int ksize, int anchor, double scale)
  1476	{
  1477	    if( ddepth == CV_8U && sdepth == CV_32S )
  1478	        return makePtr<ColumnSum<SCALING, int, uchar> >(ksize, anchor, scale);
  1479	    if( ddepth == CV_8U && sdepth == CV_16U )
  1480	        return makePtr<ColumnSum<SCALING, ushort, uchar> >(ksize, anchor, scale);
  1481	    if( ddepth == CV_8U && sdepth == CV_64F )
  1482	        return makePtr<ColumnSum<SCALING, double, uchar> >(ksize, anchor, scale);
  1483	    if( ddepth == CV_16U && sdepth == CV_32S )
  1484	        return makePtr<ColumnSum<SCALING, int, ushort> >(ksize, anchor, scale);
  1485	    if( ddepth == CV_16U && sdepth == CV_64F )
  1486	        return makePtr<ColumnSum<SCALING, double, ushort> >(ksize, anchor, scale);
  1487	    if( ddepth == CV_16S && sdepth == CV_32S )
  1488	        return makePtr<ColumnSum<SCALING, int, short> >(ksize, anchor, scale);
  1489	    if( ddepth == CV_16S && sdepth == CV_64F )
  1490	        return makePtr<ColumnSum<SCALING, double, short> >(ksize, anchor, scale);
  1491	    if( ddepth == CV_32S && sdepth == CV_32S )
  1492	        return makePtr<ColumnSum<SCALING, int, int> >(ksize, anchor, scale);
  1493	    if( ddepth == CV_32F && sdepth == CV_32S )
  1494	        return makePtr<ColumnSum<SCALING, int, float> >(ksize, anchor, scale);
  1495	    if( ddepth == CV_32F && sdepth == CV_64F )
  1496	        return makePtr<ColumnSum<SCALING, double, float> >(ksize, anchor, scale);
  1497	    if( ddepth == CV_64F && sdepth == CV_32S )
  1498	        return makePtr<ColumnSum<SCALING, int, double> >(ksize, anchor, scale);
  1499	    if( ddepth == CV_64F && sdepth == CV_64F )
  1500	        return makePtr<ColumnSum<SCALING, double, double> >(ksize, anchor, scale);
  1501	    return Ptr<BaseColumnFilter>();
  1502	}
  1503	
  1504	Ptr<BaseColumnFilter> getColumnSumFilter(int sumType, int dstType, int ksize, int anchor, double scale)
  1505	{
  1506	    CV_INSTRUMENT_REGION();
  1507	
  1508	    int sdepth = CV_MAT_DEPTH(sumType), ddepth = CV_MAT_DEPTH(dstType);
  1509	    CV_Assert( CV_MAT_CN(sumType) == CV_MAT_CN(dstType) );
  1510	
  1511	    if( anchor < 0 )
  1512	        anchor = ksize/2;
  1513	
  1514	    Ptr<BaseColumnFilter> f = (scale == 1) // box
  1515	        ? makeColumnSumFilter<SKIP_SCALING>(sdepth, ddepth, ksize, anchor, scale)
  1516	        : makeColumnSumFilter<APPLY_SCALING>(sdepth, ddepth, ksize, anchor, scale);
  1517	    if( f )
  1518	        return f;
  1519	
  1520	    CV_Error_( cv::Error::StsNotImplemented,
  1521	        ("Unsupported combination of sum format (=%d), and destination format (=%d)",
  1522	        sumType, dstType));
  1523	}
  1524	
  1525	Ptr<BaseRowColumnFilter> getRowColumnSumFilter(int srcType, int dstType, int ksize, double scale)
  1526	{
  1527	    CV_INSTRUMENT_REGION();
  1528	
  1529	    int sdepth = CV_MAT_DEPTH(srcType), ddepth = CV_MAT_DEPTH(dstType);
  1530	    CV_Assert( CV_MAT_CN(srcType) == CV_MAT_CN(dstType) );
  1531	
  1532	    if(sdepth == ddepth)
  1533	    {
  1534	        if( ksize == 3 )
  1535	        {
  1536	            if(scale==1)
  1537	            {
  1538	                // the separable path is faster for 8- and 16-bit sums on NEON (Apple M5)
  1539	#if !CV_NEON
  1540	                if( sdepth == CV_8U  )
  1541	                    return makePtr<Sum3x3<SKIP_SCALING, uchar, ushort, v_uint8, v_uint16> >(ksize, scale);
  1542	                if( sdepth == CV_16U  )
  1543	                    return makePtr<Sum3x3<SKIP_SCALING, ushort, uint32_t, v_uint16, v_uint32> >(ksize, scale);
  1544	                if( sdepth == CV_16S )
  1545	                    return makePtr<Sum3x3<SKIP_SCALING, short, int32_t, v_int16, v_int32> >(ksize, scale);
  1546	#endif
  1547	                if( sdepth == CV_32S )
  1548	                    return makePtr<Sum3x3sameType<SKIP_SCALING,  int, v_int32> >(ksize, scale);
  1549	            }
  1550	            else
  1551	            {
  1552	#if !CV_NEON
  1553	                if( sdepth == CV_8U  )
  1554	                    return makePtr<Sum3x3_8u>(ksize, scale);
  1555	                if( sdepth == CV_16U  )
  1556	                    return makePtr<Sum3x3<APPLY_SCALING, ushort, uint32_t, v_uint16, v_uint32> >(ksize, scale);
  1557	                if( sdepth == CV_16S )
  1558	                    return makePtr<Sum3x3<SKIP_SCALING, short, int32_t, v_int16, v_int32> >(ksize, scale);
  1559	#endif
  1560	                if( sdepth == CV_32S )
  1561	                    return makePtr<Sum3x3sameType<APPLY_SCALING, int, v_int32> >(ksize, scale);
  1562	            }
  1563	        }
  1564	        else if (ksize == 5)
  1565	        {
  1566	            if(scale==1)
  1567	            {
  1568	#if !CV_NEON
  1569	                if( sdepth == CV_8U  )
  1570	                    return makePtr<Sum5x5<SKIP_SCALING, uchar, ushort, v_uint8, v_uint16> >(ksize, scale);
  1571	                if( sdepth == CV_16U  )
  1572	                    return makePtr<Sum5x5<SKIP_SCALING, ushort, uint32_t, v_uint16, v_uint32> >(ksize, scale);
  1573	                if( sdepth == CV_16S )
  1574	                    return makePtr<Sum5x5<SKIP_SCALING, short, int32_t, v_int16, v_int32> >(ksize, scale);
  1575	#endif
  1576	                if( sdepth == CV_32S )
  1577	                    return makePtr<Sum5x5sameType<SKIP_SCALING, int, v_int32> >(ksize, scale); //intermediate stored can be stored in int64_t, but matching reference code to avoid output mismatch.
  1578	            }
  1579	            else
  1580	            {
  1581	#if !CV_NEON
  1582	                if( sdepth == CV_8U  )
  1583	                    return makePtr<Sum5x5_8u>(ksize, scale);
  1584	                if( sdepth == CV_16U  )
  1585	                    return makePtr<Sum5x5<APPLY_SCALING, ushort, uint32_t, v_uint16, v_uint32> >(ksize, scale);
  1586	                if( sdepth == CV_16S )
  1587	                    return makePtr<Sum5x5<APPLY_SCALING, short, int32_t, v_int16, v_int32> >(ksize, scale);
  1588	#endif
  1589	                if( sdepth == CV_32S )
  1590	                    return makePtr<Sum5x5sameType<APPLY_SCALING, int, v_int32> >(ksize, scale);
  1591	            }
  1592	        }
  1593	    }
  1594	    return NULL;
  1595	}
  1596	
  1597	Ptr<FilterEngine> createBoxFilter(int srcType, int dstType, Size ksize,
  1598	                                  Point anchor, bool normalize, int borderType)
  1599	{
  1600	    CV_INSTRUMENT_REGION();
  1601	
  1602	    int sdepth = CV_MAT_DEPTH(srcType);
  1603	    int cn = CV_MAT_CN(srcType), sumType = CV_64F;
  1604	    if( sdepth == CV_8U && CV_MAT_DEPTH(dstType) == CV_8U &&
  1605	        ksize.width*ksize.height <= 256 )
  1606	        sumType = CV_16U;
  1607	    else if( sdepth <= CV_32S && (!normalize ||
  1608	        ksize.width*ksize.height <= (sdepth == CV_8U ? (1<<23) :
  1609	            sdepth == CV_16U ? (1 << 15) : (1 << 16))) )
  1610	        sumType = CV_32S;
  1611	    sumType = CV_MAKETYPE( sumType, cn );
  1612	
  1613	    Ptr<BaseRowFilter> rowFilter = getRowSumFilter(srcType, sumType, ksize.width, anchor.x );
  1614	
  1615	    Ptr<BaseColumnFilter> columnFilter = getColumnSumFilter(sumType,
  1616	        dstType, ksize.height, anchor.y, normalize ? 1./(ksize.width*ksize.height) : 1);
  1617	
  1618	    Ptr<BaseRowColumnFilter> rowColumnFilter = nullptr;
  1619	    if(ksize.width == ksize.height &&
  1620	       (ksize.width ==3 || ksize.width ==5))
  1621	    {
  1622	        rowColumnFilter = getRowColumnSumFilter(srcType, dstType, ksize.width, normalize ? 1./(ksize.width*ksize.height) : 1);
  1623	    }
  1624	    return makePtr<FilterEngine>(Ptr<BaseFilter>(), rowFilter, columnFilter, rowColumnFilter,
  1625	           srcType, dstType, sumType, borderType );
  1626	}
  1627	
  1628	void blockSum(const Mat& src, Mat& dst, Size ksize, Point anchor,
  1629	    const Size &wsz, const Point &ofs, bool normalize, int borderType)
  1630	{
  1631	    CV_INSTRUMENT_REGION();
  1632	
  1633	    int cn = CV_MAT_CN(src.type()), sumType = CV_64F;
  1634	    sumType = CV_MAKETYPE( sumType, cn );
  1635	
  1636	    CV_Assert( CV_MAT_CN(src.type()) == CV_MAT_CN(dst.type()) );
  1637	    int sdepth = CV_MAT_DEPTH(sumType), ddepth = CV_MAT_DEPTH(dst.type());
  1638	
  1639	    if( anchor.x < 0 )
  1640	        anchor.x = ksize.width/2;
  1641	
  1642	    if( anchor.y < 0 )
  1643	        anchor.y = ksize.height/2;
  1644	
  1645	    double scale = normalize ? 1./(ksize.width*ksize.height) : 1;
  1646	
  1647	    if( ddepth == CV_32F && sdepth == CV_64F )
  1648	        blockSum<double, float> (src, dst, ksize, anchor, wsz, ofs, scale, borderType, sumType);
  1649	    else if( ddepth == CV_64F && sdepth == CV_64F )
  1650	        blockSum<double, double> (src, dst, ksize, anchor, wsz, ofs, scale, borderType, sumType);
  1651	    else
  1652	        CV_Error_( cv::Error::StsNotImplemented,
  1653	            ("Unsupported combination of sum format (=%d), and destination format (=%d)",
  1654	            sumType, dst.type()));
  1655	}
  1656	
  1657	/****************************************************************************************\
  1658	                                    Squared Box Filter
  1659	\****************************************************************************************/
  1660	namespace {
  1661	
  1662	template<typename T, typename ST>
  1663	struct SqrRowSum :
  1664	        public BaseRowFilter
  1665	{
  1666	    SqrRowSum( int _ksize, int _anchor )
  1667	    {
  1668	        ksize = _ksize;
  1669	        anchor = _anchor;
  1670	    }
  1671	
  1672	    bool isStateless() const CV_OVERRIDE { return true; }
  1673	
  1674	    virtual void operator()(const uchar* src, uchar* dst, int width, int cn) CV_OVERRIDE
  1675	    {
  1676	        CV_INSTRUMENT_REGION();
  1677	
  1678	        const T* S = (const T*)src;
  1679	        ST* D = (ST*)dst;
  1680	        int i = 0, k, ksz_cn = ksize*cn;
  1681	
  1682	        width = (width - 1)*cn;
  1683	        for( k = 0; k < cn; k++, S++, D++ )
  1684	        {
  1685	            ST s = 0;
  1686	            for( i = 0; i < ksz_cn; i += cn )
  1687	            {
  1688	                ST val = (ST)S[i];
  1689	                s += val*val;
  1690	            }
  1691	            D[0] = s;
  1692	            for( i = 0; i < width; i += cn )
  1693	            {
  1694	                ST val0 = (ST)S[i], val1 = (ST)S[i + ksz_cn];
  1695	                s += val1*val1 - val0*val0;
  1696	                D[i+cn] = s;
  1697	            }
  1698	        }
  1699	    }
  1700	};
  1701	
  1702	} // namespace anon
  1703	
  1704	Ptr<BaseRowFilter> getSqrRowSumFilter(int srcType, int sumType, int ksize, int anchor)
  1705	{
  1706	    int sdepth = CV_MAT_DEPTH(srcType), ddepth = CV_MAT_DEPTH(sumType);
  1707	    CV_Assert( CV_MAT_CN(sumType) == CV_MAT_CN(srcType) );
  1708	
  1709	    if( anchor < 0 )
  1710	        anchor = ksize/2;
  1711	
  1712	    if( sdepth == CV_8U && ddepth == CV_32S )
  1713	        return makePtr<SqrRowSum<uchar, int> >(ksize, anchor);
  1714	    if( sdepth == CV_8U && ddepth == CV_64F )
  1715	        return makePtr<SqrRowSum<uchar, double> >(ksize, anchor);
  1716	    if( sdepth == CV_16U && ddepth == CV_64F )
  1717	        return makePtr<SqrRowSum<ushort, double> >(ksize, anchor);
  1718	    if( sdepth == CV_16S && ddepth == CV_64F )
  1719	        return makePtr<SqrRowSum<short, double> >(ksize, anchor);
  1720	    if( sdepth == CV_32F && ddepth == CV_64F )
  1721	        return makePtr<SqrRowSum<float, double> >(ksize, anchor);
  1722	    if( sdepth == CV_64F && ddepth == CV_64F )
  1723	        return makePtr<SqrRowSum<double, double> >(ksize, anchor);
  1724	
  1725	    CV_Error_( cv::Error::StsNotImplemented,
  1726	              ("Unsupported combination of source format (=%d), and buffer format (=%d)",
  1727	               srcType, sumType));
  1728	}
  1729	
  1730	#endif
  1731	CV_CPU_OPTIMIZATION_NAMESPACE_END
  1732	} // namespace
