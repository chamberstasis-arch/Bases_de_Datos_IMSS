1. Rama ronda2-incapacidad (../imss-incapacidad), sin push. Commits: ebd8dd9 (X6, X15, X18) y c7ec3fa WIP: la maternidad exige un embarazo atendido antes (con 20,000: MAT 64 -> 8; antes 34 de 64 tenían embarazo).
2. Llevo el punto 4: incapacitar() solo da MAT si la madre tiene antes una consulta atendida de embarazo o control prenatal (con_embarazo, citas_p). Con 20,000: antes 64 MAT (34 con embarazo previo); ahora 8 MAT, las 8 con embarazo previo.
3. Falta: decidir si 8 MAT bastan (la cuota de MAT baja de 3 % a ~0.4 % de incapacidades; margenes.csv dice 3 %); probar carga en base propia (probar_chica.py --sin-diagrama) y commit final.
4. Opción para subir MAT: generar 2 a 5 consultas prenatales antes de una MAT elegida, en vez de descartarla.
5. Primer paso al volver: medir con 20,000 (script mat.py del scratchpad o medir_resultados.py), decidir sobre la cuota y correr probar_chica.py.
