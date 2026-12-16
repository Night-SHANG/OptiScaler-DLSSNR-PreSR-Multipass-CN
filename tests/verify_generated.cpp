#include "generated/Strings.generated.h"
#include "generated/Status.generated.h"
#include "generated/Glyphs.generated.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <set>
int main(){
 using namespace OptiScalerCN::Generated;
 std::set<std::uint64_t> set;
 std::string_view prev;
 for(const auto& row : kTranslations) {
   assert(row.key && row.zh && *row.zh);
   assert(prev < std::string_view(row.key));
   assert(set.insert(row.source.value).second);
   prev=row.key;
 }
 std::string_view known="Save Settings";
 auto saved=std::find_if(std::begin(kTranslations),std::end(kTranslations),[&](auto& row){return known==row.source;});
 assert(saved!=std::end(kTranslations));
 assert(std::string_view(saved->zh)=="保存设置");
 for(const auto& row:kStatusTranslations) {
   assert(row.source && row.text && *row.text);
   if(!row.pattern) assert(OptiScalerCN::Status::Translate(row.source, kStatusTranslations)==row.text);
 }
 std::printf("UI %zu status %zu glyphs %zu\n", std::size(kTranslations),std::size(kStatusTranslations),std::size(kGlyphs)-1);
}
