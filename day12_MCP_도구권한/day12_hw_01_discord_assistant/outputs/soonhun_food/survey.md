# 순헌관 주변 음식점 조사

기존 58건과 이번 네이버 지도 검색을 플레이스 ID 기준으로 합쳤습니다. 전체 179건 중 신규 후보는 121건입니다.

- 도보 15분 이내는 기존 엑셀에 경로 시간이 기록된 41건입니다. 동일 주소 중복 의심과 이용 대상 제한 정보는 원본 필드에 있습니다.
- 신규 후보와 기존 경로 미확인 매장은 도보 시간과 거리를 비워 두었습니다. 검색 결과에는 다른 생활권과 광고가 포함될 수 있습니다.
- 조사 검색어는 청파동1가 음식점, 청파동2가 음식점, 청파동3가 음식점, 남영동 음식점, 숙명여대 음식점, 효창동 음식점, 갈월동 음식점, 숙명여대 카페, 숙명여대 분식, 숙대입구역 음식점, 남영역 음식점입니다. 네이버 지도 검색에서 화면에 표시된 결과를 수집했습니다. 검색 노출과 조사 범위에 따라 누락될 수 있습니다.
- SQLite의 within_15 뷰로 앱 추천을 시작할 수 있습니다. 모든 행은 restaurants 테이블에 있습니다.
- 복사 가능한 목록은 survey.md, 데이터 교환 파일은 survey.json 및 survey.csv입니다.

| 상태 | 음식점 | 업종 | 도보(분) | 네이버 지도 |
|---|---|---|---:|---|
| within_15 | 삼성웰스토리 숙명여자대학교 교직원식당 | 한식 / 교내 교직원식당 | 3 | [플레이스](https://m.place.naver.com/place/1201387071/home) |
| within_15 | 달볶이 | 분식 / 체인 | 5 | [플레이스](https://m.place.naver.com/place/11822204/home) |
| within_15 | 선다래 | 종합분식 | 5 | [플레이스](https://m.place.naver.com/place/18717467/home) |
| within_15 | 버스컵떡볶이 | 분식 / 떡볶이 | 5 | [플레이스](https://m.place.naver.com/place/1822077577/home) |
| within_15 | 달콤유부 | 초밥 / 유부초밥 | 5 | [플레이스](https://m.place.naver.com/place/1802243479/home) |
| within_15 | 오밥 | 분식 / 김밥 | 5 | [플레이스](https://m.place.naver.com/place/2023946851/home) |
| within_15 | 행복은간장밥 숙명여대점 | 덮밥 / 체인 | 5 | [플레이스](https://m.place.naver.com/place/1710737342/home) |
| within_15 | 맘스터치 숙명여대점 | 패스트푸드 / 체인 | 5 | [플레이스](https://m.place.naver.com/place/37394638/home) |
| within_15 | 포라임 숙대본점 | 베트남 음식 | 5 | [플레이스](https://m.place.naver.com/place/33141786/home) |
| within_15 | 면식당 숙명여대점 | 라멘 / 체인 | 5 | [플레이스](https://m.place.naver.com/place/1710721871/home) |
| within_15 | 베스트프렌드 | 종합분식 | 5 | [플레이스](https://m.place.naver.com/place/20393083/home) |
| within_15 | 탕화쿵푸마라탕 숙대점 | 중식 / 마라탕 / 체인 | 5 | [플레이스](https://m.place.naver.com/place/1541398664/home) |
| within_15 | 웅파이 숙대입구점 | 파이 / 체인 | 5 | [플레이스](https://m.place.naver.com/place/1028073987/home) |
| within_15 | 포코타코 숙명여대점 | 멕시코 음식 | 5 | [플레이스](https://m.place.naver.com/place/3755473624/home) |
| within_15 | 포36거리 숙대점 | 쌀국수 / 체인 | 5 | [플레이스](https://m.place.naver.com/place/39402518/home) |
| within_15 | 사이공마켓 숙대점 | 베트남 음식 | 5 | [플레이스](https://m.place.naver.com/place/38520832/home) |
| within_15 | 육회킹연어킹 | 한식 / 육회와 덮밥 | 5 | [플레이스](https://m.place.naver.com/place/2051913535/home) |
| within_15 | 담결 숙명여대점 | 일식 / 덮밥 | 5 | [플레이스](https://m.place.naver.com/place/2030380298/home) |
| within_15 | 명랑핫도그 숙대점 | 핫도그 / 체인 여부 확인 필요 | 5 | [플레이스](https://m.place.naver.com/place/1796462868/home) |
| within_15 | 명랑핫도그 숙명여대점 | 핫도그 / 체인 | 5 | [플레이스](https://m.place.naver.com/place/1697433211/home) |
| within_15 | 일신기사식당 | 한식 / 일반 식당 | 5 | [플레이스](https://m.place.naver.com/place/18717848/home) |
| within_15 | 리또리또 숙대점 | 멕시코 음식 / 부리또 | 6 | [플레이스](https://m.place.naver.com/place/229295571/home) |
| within_15 | 킹스컵밥 숙대본점 | 한식 / 컵밥 | 6 | [플레이스](https://m.place.naver.com/place/37604156/home) |
| within_15 | 상하이마라꼬치 숙대입구점 | 퓨전 음식 / 꼬치 | 6 | [플레이스](https://m.place.naver.com/place/2031522431/home) |
| within_15 | 웅달우동 자가누룩제면소 숙명여대점 | 일식 / 우동 | 6 | [플레이스](https://m.place.naver.com/place/2021485043/home) |
| within_15 | 비밀베이커리 숙대점 | 베이커리 / 샌드위치 | 6 | [플레이스](https://m.place.naver.com/place/2048420718/home) |
| within_15 | 샐러디 숙명여대점 | 샐러드 / 체인 | 6 | [플레이스](https://m.place.naver.com/place/1964695450/home) |
| within_15 | 지지고 숙명여대점 | 간편식 / 체인 | 6 | [플레이스](https://m.place.naver.com/place/38226766/home) |
| within_15 | 온즈 | 양식 | 7 | [플레이스](https://m.place.naver.com/place/2000578752/home) |
| within_15 | 라리에또 숙대점 | 이탈리아 음식 | 7 | [플레이스](https://m.place.naver.com/place/13311230/home) |
| within_15 | 네코노스시 | 일식 / 초밥 | 7 | [플레이스](https://m.place.naver.com/place/1053376088/home) |
| within_15 | 신마라명가 숙대점 | 중식 / 마라탕 | 7 | [플레이스](https://m.place.naver.com/place/1988948972/home) |
| within_15 | 대한냉면 용산점 | 냉면 / 체인 | 7 | [플레이스](https://m.place.naver.com/place/1337231783/home) |
| within_15 | 마포구이마당 숙대직영점 | 돼지고기구이 | 7 | [플레이스](https://m.place.naver.com/place/1121296624/home) |
| within_15 | 닥엔돈스쪽갈비 숙대입구점 | 쪽갈비 / 체인 | 8 | [플레이스](https://m.place.naver.com/place/1196122430/home) |
| within_15 | 수정포차 | 포장마차 | 8 | [플레이스](https://m.place.naver.com/place/1120004797/home) |
| within_15 | 파자마델리 | 샌드위치 | 9 | [플레이스](https://m.place.naver.com/place/2074634921/home) |
| within_15 | 바론김밥 | 분식 / 김밥 | 10 | [플레이스](https://m.place.naver.com/place/1812852312/home) |
| within_15 | 이삭토스트 만리시장점 | 토스트 / 체인 | 10 | [플레이스](https://m.place.naver.com/place/38653656/home) |
| within_15 | 한입소반 숙대본점 | 김밥전문점 | 10 | [플레이스](https://m.place.naver.com/place/34556586/home) |
| within_15 | 상록수 연탄구이 숙대본점 | 연탄구이 | 12 | [플레이스](https://m.place.naver.com/place/1090397990/home) |
| pending | 뉴마왕핫도그 숙명여대점 | 식신 분류: 세계음식 / 아메리칸 |  | [플레이스](None) |
| pending | 다예푸드 | 한식 / 식당 운영 여부 확인 필요 |  | [플레이스](https://m.place.naver.com/place/1397090854/home) |
| pending | 동근이숯불두마리치킨 숙대점 | 치킨 / 체인 |  | [플레이스](https://m.place.naver.com/place/1850582742/home) |
| pending | 말죽거리꽈배기 | 베이커리 / 꽈배기 |  | [플레이스](None) |
| pending | 매운 족발땡기는날 | 족발 |  | [플레이스](https://m.place.naver.com/place/2026957566/home) |
| pending | 봉구스밥버거 숙명여대점 | 밥버거 / 체인 |  | [플레이스](None) |
| pending | 신룽푸마라탕 숙대점 | 마라탕 / 체인 |  | [플레이스](https://m.place.naver.com/place/1877670611/home) |
| pending | 열린마당 | 맥주 / 음식 판매 확인 필요 |  | [플레이스](https://m.place.naver.com/place/1855143856/home) |
| pending | 열정도쭈꾸미 | 주꾸미 |  | [플레이스](https://m.place.naver.com/place/36628762/home) |
| pending | 오븐데이 | 업종 확인 필요 / 체인 |  | [플레이스](https://m.place.naver.com/place/37576973/home) |
| pending | 임옥정 서울역점 | 육류 |  | [플레이스](https://m.place.naver.com/place/1563509592/home) |
| pending | 정 | 중식 |  | [플레이스](https://m.place.naver.com/place/11600155/home) |
| pending | 좋은가비어 | 맥주 / 치킨 |  | [플레이스](https://m.place.naver.com/place/2012381227/home) |
| over_15 | 구복만두 |  | 17 | [플레이스](None) |
| over_15 | 양문 숯불갈비 본점 |  | 17 | [플레이스](None) |
| over_15 | 별진화로구이 |  | 19 | [플레이스](None) |
| over_15 | 구퉁이 용산남영역점 |  | 19 | [플레이스](None) |
| route_unverified | 잠시 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/1583637751/home) |
| route_unverified | 양평매운탕 | 매운탕,해물탕 |  | [플레이스](https://m.place.naver.com/restaurant/19882498/home) |
| route_unverified | BHC치킨 숙대점 | 치킨,닭강정 |  | [플레이스](https://m.place.naver.com/restaurant/37633676/home) |
| route_unverified | 토담 | 전통,민속주점 |  | [플레이스](https://m.place.naver.com/restaurant/21048837/home) |
| route_unverified | 바다잔치 | 생선회 |  | [플레이스](https://m.place.naver.com/restaurant/18135585/home) |
| route_unverified | 이디야커피 용산청파점 | 카페 |  | [플레이스](https://m.place.naver.com/restaurant/1655072412/home) |
| route_unverified | 짱맛있어김밥 | 김밥 |  | [플레이스](https://m.place.naver.com/restaurant/1074989789/home) |
| route_unverified | 대구막창껍데기 | 곱창,막창,양 |  | [플레이스](https://m.place.naver.com/restaurant/1086932080/home) |
| route_unverified | 갑돌네 | 한식 |  | [플레이스](https://m.place.naver.com/restaurant/37130493/home) |
| route_unverified | 네네치킨 숙대점 | 치킨,닭강정 |  | [플레이스](https://m.place.naver.com/restaurant/37179644/home) |
| route_unverified | 야인촌 | 맥주,호프 |  | [플레이스](https://m.place.naver.com/restaurant/59131538/home) |
| route_unverified | 청파도 | 술집 |  | [플레이스](https://m.place.naver.com/restaurant/1105508861/home) |
| route_unverified | K비빔밥 덮밥플러스 용산점 | 한식 |  | [플레이스](https://m.place.naver.com/restaurant/1099804647/home) |
| route_unverified | 나성중식 | 중식당 |  | [플레이스](https://m.place.naver.com/restaurant/1212907792/home) |
| route_unverified | 리코타델리샵 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/2047345415/home) |
| route_unverified | 구이포차 | 포장마차 |  | [플레이스](https://m.place.naver.com/restaurant/13507648/home) |
| route_unverified | 요거트월드 용산점 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/1527199401/home) |
| route_unverified | 인밸류어블 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/1173794646/home) |
| route_unverified | 청파냉면 본점 | 한식 |  | [플레이스](https://m.place.naver.com/restaurant/1165773328/home) |
| route_unverified | 지랄닭발 숙대점 | 닭발 |  | [플레이스](https://m.place.naver.com/restaurant/1965167744/home) |
| route_unverified | 이조본가 | 족발,보쌈 |  | [플레이스](https://m.place.naver.com/restaurant/1095134405/home) |
| route_unverified | 장군갈비 | 육류,고기요리 |  | [플레이스](https://m.place.naver.com/restaurant/20847430/home) |
| route_unverified | 짱호프타운 | 요리주점 |  | [플레이스](https://m.place.naver.com/restaurant/18135615/home) |
| route_unverified | 사이공마켓쌀국수 | 베트남음식 |  | [플레이스](https://m.place.naver.com/restaurant/1535515933/home) |
| route_unverified | 파스타예요 서울역점 | 양식 |  | [플레이스](https://m.place.naver.com/restaurant/1043303380/home) |
| route_unverified | 쌍대포소금구이 본점 | 돼지고기구이 |  | [플레이스](https://m.place.naver.com/restaurant/11711391/home) |
| route_unverified | 호코 숙대입구점 | 일식당 |  | [플레이스](https://m.place.naver.com/restaurant/2002608835/home) |
| route_unverified | 양은이네 숙대입구역점 | 한식 |  | [플레이스](https://m.place.naver.com/restaurant/2087758782/home) |
| route_unverified | 더함 | 한식 |  | [플레이스](https://m.place.naver.com/restaurant/13586350/home) |
| route_unverified | 무뚝 숙대본점 | 육류,고기요리 |  | [플레이스](https://m.place.naver.com/restaurant/2020876827/home) |
| route_unverified | CANARIA | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/2072069014/home) |
| route_unverified | 아베크엘 | 브런치카페 |  | [플레이스](https://m.place.naver.com/restaurant/2031937586/home) |
| route_unverified | 만나칼국수 | 칼국수,만두 |  | [플레이스](https://m.place.naver.com/restaurant/1593059414/home) |
| route_unverified | 가야해장 용산본점 | 해장국 |  | [플레이스](https://m.place.naver.com/restaurant/1993977929/home) |
| route_unverified | 교촌치킨 숙대점 | 치킨,닭강정 |  | [플레이스](https://m.place.naver.com/restaurant/1805379721/home) |
| route_unverified | 이삭토스트 숙명여대점 | 토스트 |  | [플레이스](https://m.place.naver.com/restaurant/38227453/home) |
| route_unverified | 스타벅스 숙명여대정문점 | 카페 |  | [플레이스](https://m.place.naver.com/restaurant/1771163128/home) |
| route_unverified | 로스터리 카페 505 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/1046760730/home) |
| route_unverified | 카페인중독 숙대입구점 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/1303308887/home) |
| route_unverified | 금강산식당 | 한식 |  | [플레이스](https://m.place.naver.com/restaurant/13326495/home) |
| route_unverified | 와플하우스 | 와플 |  | [플레이스](https://m.place.naver.com/restaurant/11620882/home) |
| route_unverified | 할리스 숙대입구점 | 카페 |  | [플레이스](https://m.place.naver.com/restaurant/1994337334/home) |
| route_unverified | 만천재 서울역점 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/1225550404/home) |
| route_unverified | 신청파찹쌀순대 | 순대,순댓국 |  | [플레이스](https://m.place.naver.com/restaurant/1567420946/home) |
| route_unverified | 중화요리연 숙대입구점 | 중식당 |  | [플레이스](https://m.place.naver.com/restaurant/2069431521/home) |
| route_unverified | 스시차림 | 초밥,롤 |  | [플레이스](https://m.place.naver.com/restaurant/1120716091/home) |
| route_unverified | 다이빙룸 | 양식 |  | [플레이스](https://m.place.naver.com/restaurant/1202589603/home) |
| route_unverified | 나폴리키친 | 피자 |  | [플레이스](https://m.place.naver.com/restaurant/20521260/home) |
| route_unverified | 레이브피자 | 피자 |  | [플레이스](https://m.place.naver.com/restaurant/1420182118/home) |
| route_unverified | 샹츠마라 숙명여대점 | 마라탕 |  | [플레이스](https://m.place.naver.com/restaurant/1522588025/home) |
| route_unverified | 남영역 잉어빵 | 베이커리 |  | [플레이스](https://m.place.naver.com/restaurant/1033235457/home) |
| route_unverified | 쥬케로카페 숙대점 | 브런치카페 |  | [플레이스](https://m.place.naver.com/restaurant/1580738812/home) |
| route_unverified | 킵햅 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/1953693263/home) |
| route_unverified | 킷테 | 카페 |  | [플레이스](https://m.place.naver.com/restaurant/1139206641/home) |
| route_unverified | 라따뚜이 인 서울 | 프랑스음식 |  | [플레이스](https://m.place.naver.com/restaurant/1895987592/home) |
| route_unverified | 부암동치킨 | 치킨,닭강정 |  | [플레이스](https://m.place.naver.com/restaurant/31413184/home) |
| route_unverified | 청파오징어 | 오징어요리 |  | [플레이스](https://m.place.naver.com/restaurant/2039999985/home) |
| route_unverified | 고시고시 숙대입구역직영점 | 일식당 |  | [플레이스](https://m.place.naver.com/restaurant/2062330737/home) |
| route_unverified | 까치네분식 | 종합분식 |  | [플레이스](https://m.place.naver.com/restaurant/1027383007/home) |
| route_unverified | 피쇽 | 스파게티,파스타전문 |  | [플레이스](https://m.place.naver.com/restaurant/1258861100/home) |
| route_unverified | 텅앤빈 청파 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/2059651832/home) |
| route_unverified | 강릉길감자 | 종합분식 |  | [플레이스](https://m.place.naver.com/restaurant/2046744666/home) |
| route_unverified | 버거리 숙대입구점 | 햄버거 |  | [플레이스](https://m.place.naver.com/restaurant/1193558586/home) |
| route_unverified | 삼정카페 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/37160501/home) |
| route_unverified | 치즈버거하우스 | 햄버거 |  | [플레이스](https://m.place.naver.com/restaurant/2017087608/home) |
| route_unverified | 투썸플레이스 숙명여대점 | 카페 |  | [플레이스](https://m.place.naver.com/restaurant/2016706342/home) |
| route_unverified | 준로띠 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/1993008086/home) |
| route_unverified | 메가MGC커피 숙명여대점 | 카페 |  | [플레이스](https://m.place.naver.com/restaurant/1206510648/home) |
| route_unverified | 청파동 위드달걀빵 숙명여대 본점 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/1643832594/home) |
| route_unverified | 버거인 | 햄버거 |  | [플레이스](https://m.place.naver.com/restaurant/36314854/home) |
| route_unverified | 때가이르매 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/667716278/home) |
| route_unverified | 독립밀방 서울역 | 양식 |  | [플레이스](https://m.place.naver.com/restaurant/1904857524/home) |
| route_unverified | 도레도레 서울역점 | 케이크전문 |  | [플레이스](https://m.place.naver.com/restaurant/391766577/home) |
| route_unverified | 육화연 남영본점 | 육류,고기요리 |  | [플레이스](https://m.place.naver.com/restaurant/2083446275/home) |
| route_unverified | 옹계집숯불닭갈비 남영점 | 닭갈비 |  | [플레이스](https://m.place.naver.com/restaurant/1722136865/home) |
| route_unverified | 오봉집 숙대입구점 | 한식 |  | [플레이스](https://m.place.naver.com/restaurant/1638742907/home) |
| route_unverified | 화양연가 | 양갈비 |  | [플레이스](https://m.place.naver.com/restaurant/1116772772/home) |
| route_unverified | 도원스타일 서울역점 | 중식당 |  | [플레이스](https://m.place.naver.com/restaurant/1194223126/home) |
| route_unverified | 압돈 용산점 | 돼지고기구이 |  | [플레이스](https://m.place.naver.com/restaurant/1134455479/home) |
| route_unverified | 굽네치킨 청파숙대역점 | 치킨,닭강정 |  | [플레이스](https://m.place.naver.com/restaurant/2008982507/home) |
| route_unverified | 똘래미 남영본점 | 육류,고기요리 |  | [플레이스](https://m.place.naver.com/restaurant/2023266132/home) |
| route_unverified | 이춘복참치 용산본점 | 생선회 |  | [플레이스](https://m.place.naver.com/restaurant/13575201/home) |
| route_unverified | 초대창 서울역점 | 곱창,막창,양 |  | [플레이스](https://m.place.naver.com/restaurant/2084302855/home) |
| route_unverified | 초원 | 육류,고기요리 |  | [플레이스](https://m.place.naver.com/restaurant/1319862091/home) |
| route_unverified | 용산화로 | 육류,고기요리 |  | [플레이스](https://m.place.naver.com/restaurant/1617112857/home) |
| route_unverified | 마츠도 서울역점 | 일본식라면 |  | [플레이스](https://m.place.naver.com/restaurant/1317463665/home) |
| route_unverified | osiu | 와인 |  | [플레이스](https://m.place.naver.com/restaurant/1374545196/home) |
| route_unverified | 산카이 숙대입구점 | 이자카야 |  | [플레이스](https://m.place.naver.com/restaurant/34519105/home) |
| route_unverified | 달맞이광장바베큐 남영점 | 맥주,호프 |  | [플레이스](https://m.place.naver.com/restaurant/2084362871/home) |
| route_unverified | 도온 서울역점 | 한식 |  | [플레이스](https://m.place.naver.com/restaurant/1551882112/home) |
| route_unverified | 양문 숯불갈비 본점 | 육류,고기요리 |  | [플레이스](https://m.place.naver.com/restaurant/1134380329/home) |
| route_unverified | 청기와타운 남영점 | 육류,고기요리 |  | [플레이스](https://m.place.naver.com/restaurant/1879213294/home) |
| route_unverified | 피롤츠커피하우스 숙대입구역점 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/2073841361/home) |
| route_unverified | 양계장 닭한마리 | 닭요리 |  | [플레이스](https://m.place.naver.com/restaurant/1577258381/home) |
| route_unverified | 난로연 남영점 | 육류,고기요리 |  | [플레이스](https://m.place.naver.com/restaurant/1951454277/home) |
| route_unverified | 뿌리 서울 | 양식 |  | [플레이스](https://m.place.naver.com/restaurant/2006741663/home) |
| route_unverified | 파리크라상 서울역점 | 베이커리 |  | [플레이스](https://m.place.naver.com/restaurant/18132250/home) |
| route_unverified | 해신관 용산 | 한식 |  | [플레이스](https://m.place.naver.com/restaurant/2098140743/home) |
| route_unverified | 아뜰리에콩포트 효창 | 브런치카페 |  | [플레이스](https://m.place.naver.com/restaurant/2015930326/home) |
| route_unverified | 산해촌 | 요리주점 |  | [플레이스](https://m.place.naver.com/restaurant/2044965533/home) |
| route_unverified | 육몽 용산직영점 | 육류,고기요리 |  | [플레이스](https://m.place.naver.com/restaurant/1639516083/home) |
| route_unverified | 발효미학 효창공원 | 떡카페 |  | [플레이스](https://m.place.naver.com/restaurant/1922084764/home) |
| route_unverified | 마타사 효창 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/1856240336/home) |
| route_unverified | 코쿤 | 브런치카페 |  | [플레이스](https://m.place.naver.com/restaurant/1755180693/home) |
| route_unverified | 오티오커피 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/1306448070/home) |
| route_unverified | 우스블랑 | 베이커리 |  | [플레이스](https://m.place.naver.com/restaurant/1699309891/home) |
| route_unverified | 구위 브런치바 | 이탈리아음식 |  | [플레이스](https://m.place.naver.com/restaurant/1997206129/home) |
| route_unverified | 에이미베이크샵 효창 | 브런치카페 |  | [플레이스](https://m.place.naver.com/restaurant/2056812194/home) |
| route_unverified | 온오프커피 효창 | 카페 |  | [플레이스](https://m.place.naver.com/restaurant/2098947047/home) |
| route_unverified | 히즈윌 셀러브레이션 스튜디오 | 케이크전문 |  | [플레이스](https://m.place.naver.com/restaurant/1842425295/home) |
| route_unverified | 퍼플보울 용산점 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/2035173220/home) |
| route_unverified | 빌라앰버시 | 카페,디저트 |  | [플레이스](https://m.place.naver.com/restaurant/1942081054/home) |
| route_unverified | 남대문 통통김밥 회현점 | 김밥 |  | [플레이스](https://m.place.naver.com/restaurant/1693889419/home) |
| route_unverified | 계경순대국 숙대입구역점 | 순대,순댓국 |  | [플레이스](https://m.place.naver.com/restaurant/37774878/home) |
| route_unverified | 신전떡볶이 숙대점 | 분식 |  | [플레이스](https://m.place.naver.com/restaurant/1736475832/home) |
| route_unverified | 신용산닭한마리 본점 | 닭요리 |  | [플레이스](https://m.place.naver.com/restaurant/1663322049/home) |
| route_unverified | 동화고옥 서울역점 | 육류,고기요리 |  | [플레이스](https://m.place.naver.com/restaurant/1181024348/home) |
| route_unverified | 별진화로구이 | 육류,고기요리 |  | [플레이스](https://m.place.naver.com/restaurant/18138022/home) |
| route_unverified | 다래횟집 | 생선회 |  | [플레이스](https://m.place.naver.com/restaurant/1939663883/home) |
| route_unverified | 도만다 남영점 | 피자 |  | [플레이스](https://m.place.naver.com/restaurant/1918720141/home) |
| route_unverified | 라운지엑스24h 용산더프라임점 | 카페 |  | [플레이스](https://m.place.naver.com/restaurant/2025148282/home) |
