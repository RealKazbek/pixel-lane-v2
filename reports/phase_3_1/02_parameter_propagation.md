# 02. Передача параметров (Parameter Propagation)

`run_single_experiment` принимает `controller_params`, формирует `PLATCConfig(**cfg_kwargs)` для каждого TLS и записывает `config_hash` и `effective_params` в метаданные.
