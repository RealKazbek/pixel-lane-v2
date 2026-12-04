# 08. Сетевая координация

Сохранение нативных сдвигов `(sim_step - offset_s) % cyc` в сочетании с `PLATCV4Controller` улучшило `pl_atc_v4_native` относительно `pl_atc_v3_native` на `almaty_corridor` (`15.580` vs `16.286` с) и `almaty_district` (`54.874` vs `55.616` с).
