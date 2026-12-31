::ILANG
[TYPE:rules][PROJECT:motogear-deals][LANG:zh]
::STATE{@SITE, role:美国摩托车装备官方促销索引, config:.ilang/site.ilang}
::MODULE{ALLOWED|title:允许操作}
  维护官方来源、模板、测试和英文文案。更新前先检查公开 robots.txt。
  运行 python scraper.py 和 python build.py 以及 python verify.py。调整 cron 后用 python config.py 同步。
::RULE{无清晰在售价或型号⇒跳过。用厂商、型号、币种去重。不得拿划线价当现价}
::RULE{仅限获批且明确允许优惠内容的推广链接。保留来源和披露}
::RULE{改域名⇒先核对 Pages 实际域名，再更新 domain 和 base_url 并核对 sitemap}
::BOUNDARY{never:伪造优惠价格期限库存佣金，绕过登录反爬，提交密钥，注入 cookie，品牌词竞价，买粉刷量|scope:permanent}
