# Changelog

## [0.4.0](https://github.com/lukassto/navyk/compare/v0.3.1...v0.4.0) (2026-12-10)


### ⚠ BREAKING CHANGES

* ship the party mod inside the navyk plugin ([#27](https://github.com/lukassto/navyk/issues/27))

### Features

* score skills, put new ones on probation and archive harmful ones ([#23](https://github.com/lukassto/navyk/issues/23)) ([767f4f7](https://github.com/lukassto/navyk/commit/767f4f7b3f0e8815370bce6ca3c246ef6f08aebb))
* ship the party mod inside the navyk plugin ([#27](https://github.com/lukassto/navyk/issues/27)) ([c303a3e](https://github.com/lukassto/navyk/commit/c303a3efff2b29cb174730fda1849222f6b1073a))
* show background skill events in the mod and add navyk code ([#31](https://github.com/lukassto/navyk/issues/31)) ([1ea3ca3](https://github.com/lukassto/navyk/commit/1ea3ca36e87fdec0bd3d2f9cc2b6739564967f60))


### Bug fixes

* close the defects found by the 0.3.1 test ([#26](https://github.com/lukassto/navyk/issues/26)) ([f84135f](https://github.com/lukassto/navyk/commit/f84135fa26ae75272e4c659c270ba56aa2485f33))
* create state files private and harden the lock, notices and terminal output ([#45](https://github.com/lukassto/navyk/issues/45)) ([903d5fe](https://github.com/lukassto/navyk/commit/903d5fe4de773967ff34be0b8eb3e9cab3e9341e))
* do not archive a useful project rule because its eval shows no gain ([#44](https://github.com/lukassto/navyk/issues/44)) ([1189d1a](https://github.com/lukassto/navyk/commit/1189d1a1f815f05177852dd669a1c38b0cdb7c75))
* do not write bytecode into the installed plugin folder ([#29](https://github.com/lukassto/navyk/issues/29)) ([0e16c65](https://github.com/lukassto/navyk/commit/0e16c6583cf9852c2b0515149ac45cc1ec6aa95a))
* find sessions with a relocated home and name learned skills at session start ([#36](https://github.com/lukassto/navyk/issues/36)) ([ff203cc](https://github.com/lukassto/navyk/commit/ff203cc2469783826f856b4bdc4aa544a29ecd51))
* list every owner-only command in the hints ([#42](https://github.com/lukassto/navyk/issues/42)) ([cf8a015](https://github.com/lukassto/navyk/commit/cf8a015eb9bd537c6d30d4cc5b1a0f71c788a9e1))
* make repeated instructions become skills, not memory facts ([#32](https://github.com/lukassto/navyk/issues/32)) ([3b973a5](https://github.com/lukassto/navyk/commit/3b973a514a870516317277a05e0f81aa6671fb19))
* never put reviewer drafts below .claude, even when NAVYK_HOME is ([#37](https://github.com/lukassto/navyk/issues/37)) ([d0c2bee](https://github.com/lukassto/navyk/commit/d0c2beeebf5d10e4dcefbe8f87d704153133220c))
* record exactly how many tool calls a review covered ([#30](https://github.com/lukassto/navyk/issues/30)) ([1d7181b](https://github.com/lukassto/navyk/commit/1d7181b592b921cd9dd2fb0016aa77aafea15d23))


### Documentation

* add a how-to for trying next and renumber the duplicate ADR 0041 ([#33](https://github.com/lukassto/navyk/issues/33)) ([fb44ec1](https://github.com/lukassto/navyk/commit/fb44ec1a27e55232b587098160fe5f8d5ac187e5))
* fix the reference generators and add the missing pages ([#40](https://github.com/lukassto/navyk/issues/40)) ([14077e0](https://github.com/lukassto/navyk/commit/14077e0657893760e26f7db5024a302b99a0e660))
* make the README and the explanation pages true to the code ([#39](https://github.com/lukassto/navyk/issues/39)) ([36bfc63](https://github.com/lukassto/navyk/commit/36bfc631f4119757212995530d6091e681c9a7a1))
* remove the decision records and keep their reasons in the docs ([#35](https://github.com/lukassto/navyk/issues/35)) ([2ca33c9](https://github.com/lukassto/navyk/commit/2ca33c9b3796d7d8a7328abead28e2835352f36d))
* say how the owner code and the approval setting really work ([#38](https://github.com/lukassto/navyk/issues/38)) ([92f2b94](https://github.com/lukassto/navyk/commit/92f2b94126a84da142ca11756ee7e2a6d273e6ee))

## [0.3.1](https://github.com/lukassto/navyk/compare/v0.3.0...v0.3.1) (2026-12-09)


### Bug fixes

* read a staged item as one JSON object in the doctor state check ([#20](https://github.com/lukassto/navyk/issues/20)) ([65eb591](https://github.com/lukassto/navyk/commit/65eb5918b40f7efb545d070062082e07c64da0d0))

## [0.3.0](https://github.com/lukassto/navyk/compare/v0.2.0...v0.3.0) (2026-12-09)


### Features

* add learn, adopt, audit and recall browsing ([#17](https://github.com/lukassto/navyk/issues/17)) ([261b1aa](https://github.com/lukassto/navyk/commit/261b1aa3dccb768e37544e83c6192a2ec07d76e5))
* learn automatically by default and split taint into two tiers ([#15](https://github.com/lukassto/navyk/issues/15)) ([ec08959](https://github.com/lukassto/navyk/commit/ec08959db8a686838f6404727b2487e6ec990f45))
* sharper lessons, curator dry run and skill usage signals ([#16](https://github.com/lukassto/navyk/issues/16)) ([953a79c](https://github.com/lukassto/navyk/commit/953a79c40843924d613365201540ea30fffec4fb))

## [0.2.0](https://github.com/lukassto/navyk/compare/v0.1.2...v0.2.0) (2026-12-09)


### Features

* add navyk explain, why a session taught nothing ([#12](https://github.com/lukassto/navyk/issues/12)) ([b52c371](https://github.com/lukassto/navyk/commit/b52c37195a90e1530af2404c3ac1e601f2f176e7))
* add navyk log, one timeline of what navyk did ([#11](https://github.com/lukassto/navyk/issues/11)) ([9013d51](https://github.com/lukassto/navyk/commit/9013d51df32886f8c56954958183ae75bf432952))

## [0.1.2](https://github.com/lukassto/navyk/compare/v0.1.1...v0.1.2) (2026-12-09)


### Bug fixes

* keep the owner's turns when the digest is cut ([#8](https://github.com/lukassto/navyk/issues/8)) ([dbaa309](https://github.com/lukassto/navyk/commit/dbaa3097427cd50a8dd92ca82148ea3a74295ea1))

## [0.1.1](https://github.com/lukassto/navyk/compare/v0.1.0...v0.1.1) (2026-12-09)


### Bug fixes

* keep reviewer drafts outside the .claude folder ([#4](https://github.com/lukassto/navyk/issues/4)) ([a2f819b](https://github.com/lukassto/navyk/commit/a2f819bba7eb288aa7b46766524c649f5a1ed18a))

## 0.1.0 (2026-12-09)


### Features

* initial release of navyk ([#1](https://github.com/lukassto/navyk/issues/1)) ([9e71221](https://github.com/lukassto/navyk/commit/9e71221803ca39dac4f367707d0341a108e38bcf))
