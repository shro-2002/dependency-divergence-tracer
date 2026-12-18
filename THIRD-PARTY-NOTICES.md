# Third-party notices

Original Divergence Tracer material is distributed under the [MIT license](LICENSE). The third-party fixture identified below is carried under the GeoPandas BSD 3-Clause terms. The project's MIT license does not replace those terms.

## GeoPandas issue reproduction fixture

The `ISSUE_WKB` hexadecimal geometry fixture in `validation/geopandas/workload.py` is from the reproduction posted by `benoit9126` in [GeoPandas issue #3713](https://github.com/geopandas/geopandas/issues/3713). Divergence Tracer uses the exact geometry value in two source validation cases. The installed tracer wheel does not include this fixture.

The GeoPandas repository carries the [BSD 3-Clause license](https://github.com/geopandas/geopandas/blob/b39e5de8e5e4da9683ef7774f0c7a7b0921caf69/LICENSE.txt). The reproduction is carried under the documented repository-license basis in [GitHub's contribution terms](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#6-contributions-under-repository-license).

The validation runner separately checks out GeoPandas and applies the relevant hunk of the upstream WKB regression test in a disposable clone. [Upstream fix and test attribution](https://github.com/geopandas/geopandas/pull/3714)

## GeoPandas BSD 3-Clause license text

```text
Copyright (c) 2013-2022, GeoPandas developers.
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

 * Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.
 * Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.
 * Neither the name of GeoPandas nor the names of its contributors may
   be used to endorse or promote products derived from this software without
   specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR
ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
(INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON
ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```
