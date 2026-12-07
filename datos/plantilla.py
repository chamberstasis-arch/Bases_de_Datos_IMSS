"""Plantilla de valores para los datos FICTICIOS: nombres, apellidos, puestos, padecimientos y textos clínicos.

Las listas son amplias para que, con un millón de personas, los valores no se repitan a cada rato, y van ordenadas
de más a menos frecuentes (el generador da más peso a las primeras, como ocurre en la población real).
Las reglas por sexo y edad evitan combinaciones imposibles: embarazo en hombres, próstata en mujeres, demencia
senil en niños, control del niño sano en adultos, etc.
"""
import re


def _unicos(texto):
    vistos = []
    for x in texto.split(','):
        x = ' '.join(x.split())
        if x and x not in vistos:
            vistos.append(x)
    return vistos


# ------------------------------------------------------------------------------------------- nombres
# Tradicionales (más comunes en quienes nacieron antes de 1980) y actuales (después de 1995).
HOMBRES_TRADICIONALES = _unicos("""
José, Juan, Luis, Francisco, Jesús, Antonio, Manuel, Pedro, Miguel, Carlos, Jorge, Alejandro, Roberto, Fernando,
Ricardo, Javier, Rafael, Eduardo, Martín, Sergio, Raúl, Mario, Arturo, Alberto, Héctor, Enrique, Gerardo, Víctor,
Ramón, Rubén, Salvador, Guillermo, Hugo, Ángel, Alfredo, Armando, Ignacio, Rodolfo, Ernesto, Gustavo, Jaime, Julio,
Pablo, Andrés, Óscar, Felipe, Agustín, Alfonso, Rogelio, Marco, Mauricio, César, Gilberto, Gregorio, Humberto,
Ismael, Joaquín, Leopoldo, Lucio, Marcos, Margarito, Moisés, Octavio, Pascual, Porfirio, Reynaldo, Rigoberto,
Rosendo, Santos, Simón, Teodoro, Valentín, Vicente, Wilfrido, Abel, Adolfo, Amado, Anselmo, Aurelio, Bernardo,
Cirilo, Clemente, Cristóbal, Delfino, Efraín, Eliseo, Eusebio, Evaristo, Ezequiel, Faustino, Federico, Fermín,
Filiberto, Florencio, Genaro, Germán, Gonzalo, Heriberto, Hilario, Horacio, Jacinto, Jerónimo, Justino, Lázaro,
Macario, Marcelino, Marcial, Mariano, Maximino, Melchor, Nazario, Néstor, Noé, Pío, Refugio, Román, Sabino,
Tiburcio, Timoteo, Urbano, Venancio, Wenceslao, Abraham, Benito, Cándido, Crescencio, Domingo, Eleazar, Emeterio,
Erasmo, Esteban, Eulalio, Gabino, Gaudencio, Isidro, Jacobo, Leobardo, Leonardo, Lorenzo, Marcelo, Nicolás,
Nicolás, Odilón, Pantaleón, Plácido, Primitivo, Prudencio, Rosalío, Severiano, Silvestre, Tomás, Ulises, Zeferino
""")
HOMBRES_ACTUALES = _unicos("""
Santiago, Mateo, Sebastián, Leonardo, Emiliano, Diego, Daniel, Alexander, Maximiliano, Thiago, Iker, Gael, Rodrigo,
Ángel, Matías, Nicolás, Samuel, Adrián, Gabriel, David, Isaac, Emilio, Tomás, Bruno, Joaquín, Julián, Lucas, Liam,
Dylan, Ian, Kevin, Brayan, Christian, Erick, Iván, Omar, Israel, Jonathan, Joel, Alan, Uriel, Saúl, Axel, Aarón,
Josué, Rolando, Renato, Fabián, Edgar, Elías, Damián, Darío, Alonso, Benjamín, Camilo, Bryan, Cristian, Eduardo,
Esteban, Hugo, Ismael, Jair, Jared, Leonel, Luciano, Marcos, Mauricio, Octavio, Patricio, Rafael, Ricardo, Rubén,
Valentín, Yahir, Zaid, Abdiel, Aldo, Alexis, Ariel, Brandon, Cristopher, Derek, Eithan, Emmanuel, Enrique, Ezequiel,
Fernando, Gerardo, Gustavo, Héctor, Jesús, Jorge, José, Juan, Luis, Manuel, Mario, Miguel, Pablo, Roberto, Sergio,
Víctor, Andrés, Antonio, Carlos, Francisco, Alejandro, Arturo, Eric, Ernesto, Giovanni, Jafet, Josafat, Kaleb,
Ulises, Yael, Zabdiel, Abel, Adán, Amir, Bastián, Caleb, Dante, Elián, Fausto, Gonzalo, Hernán, Ignacio, Jacobo
""")
MUJERES_TRADICIONALES = _unicos("""
María, Guadalupe, Juana, Margarita, Verónica, Leticia, Rosa, Francisca, Teresa, Alicia, Patricia, Elizabeth,
Gabriela, Silvia, Martha, Adriana, Alejandra, Claudia, Laura, Araceli, Yolanda, Gloria, Josefina, Sandra, Carmen,
Ana, Elena, Lucía, Isabel, Mónica, Norma, Beatriz, Lorena, Graciela, Irma, Julia, Esther, Rocío, Angélica,
Cristina, Maribel, Miriam, Erika, Elsa, Estela, Eva, Fabiola, Hilda, Judith, Lourdes, Luz, Magdalena, Marisol,
Matilde, Mercedes, Noemí, Olga, Pilar, Raquel, Reyna, Rosalía, Rosario, Ruth, Sara, Sonia, Susana, Virginia,
Adela, Agustina, Amalia, Amparo, Antonia, Aurora, Azucena, Bertha, Blanca, Catalina, Cecilia, Concepción,
Consuelo, Delia, Dolores, Dora, Edith, Elvira, Emma, Enriqueta, Ernestina, Esperanza, Eugenia, Evangelina, Felipa,
Filomena, Florencia, Gregoria, Herminia, Ignacia, Inés, Irene, Joaquina, Leonor, Lidia, Lilia, Lucila, Manuela,
Marcela, Micaela, Ofelia, Paula, Petra, Ramona, Rebeca, Remedios, Rufina, Soledad, Socorro, Tomasa, Trinidad,
Victoria, Yadira, Zenaida, Celia, Clara, Elodia, Emilia, Eréndira, Estefanía, Eulalia, Gertrudes, Hortensia,
Imelda, Isidra, Jovita, Leonila, Lorenza, Magdalena, Natividad, Otilia, Paulina, Perla, Refugio, Sabina, Teódula
""")
MUJERES_ACTUALES = _unicos("""
Ximena, Valeria, Renata, Camila, Regina, Sofía, Victoria, Natalia, Romina, Valentina, Isabella, Mía, Emilia,
Abril, Aitana, Paula, Montserrat, Fátima, Itzel, Dulce, Jimena, Melanie, Alondra, Allison, Ashley, Kimberly,
Yaretzi, Danna, Nicole, Hannah, Zoe, Luciana, Julieta, Constanza, Antonella, Frida, Citlali, Nayeli, Xóchitl,
Daniela, Fernanda, Andrea, Karla, Karina, Mariana, Diana, Paola, Brenda, Jessica, Lizbeth, Liliana, Mayra, Nancy,
Tania, Viridiana, Yesenia, Jazmín, Ivonne, Gisela, Carolina, Jacqueline, Marisol, Arely, Areli, Berenice, Briseida,
Dayana, Evelyn, Fernanda, Giselle, Iris, Ivanna, Janet, Jaqueline, Joselyn, Karen, Leslie, Lizeth, Lucero,
Marlene, Michelle, Mildred, Monserrat, Nadia, Nataly, Pamela, Priscila, Rubí, Samantha, Selene, Sherlyn, Tamara,
Vanessa, Wendy, Yamileth, Yaritza, Zaira, Ariadna, Arlette, Bianca, Carla, Elisa, Estrella, Galilea, Guadalupe,
Ingrid, Irlanda, Josefina, Kenia, Lía, Maite, Margarita, Miranda, Noelia, Odalys, Sarahí, Ximena, Yuliana, Zoé
""")
# Segundo nombre de los nombres compuestos (José Luis, María Guadalupe, María del Carmen…)
PRIMERO_COMPUESTO_H = ['José', 'Juan', 'Luis', 'Jesús', 'Miguel', 'Carlos', 'Jorge', 'Víctor', 'Francisco']
SEGUNDO_H = _unicos("""
Luis, Antonio, Manuel, Carlos, Alberto, Ángel, Alfredo, Guadalupe, de Jesús, Francisco, Javier, Pablo, José,
Martín, Fernando, Eduardo, Ramón, Roberto, Daniel, Armando, Arturo, Enrique, Gabriel, Ignacio, Rafael, Emilio
""")
PRIMERO_COMPUESTO_M = ['María', 'María', 'María', 'Ana', 'Rosa', 'Luz', 'Martha', 'Blanca', 'Laura']
SEGUNDO_M = _unicos("""
Guadalupe, del Carmen, de los Ángeles, Elena, Isabel, Fernanda, José, Teresa, de Jesús, Luisa, Cristina, Eugenia,
del Rosario, de la Luz, Concepción, Dolores, Esther, Patricia, Alejandra, Gabriela, Josefina, Magdalena, Sofía,
Victoria, Lourdes, Mercedes, Leticia, Elizabeth, Estela, del Socorro, Inés, Paula, Karen, Belén, Ximena
""")

APELLIDOS = _unicos("""
Hernández, García, Martínez, López, González, Pérez, Rodríguez, Sánchez, Ramírez, Cruz, Flores, Gómez, Morales,
Vázquez, Jiménez, Reyes, Díaz, Torres, Gutiérrez, Ruiz, Mendoza, Aguilar, Ortiz, Moreno, Castillo, Romero,
Álvarez, Méndez, Chávez, Rivera, Juárez, Ramos, Domínguez, Herrera, Medina, Castro, Vargas, Guzmán, Velázquez,
Muñoz, Rojas, Contreras, Salazar, Luna, Ortega, Santiago, Guerrero, Bautista, Estrada, Cortés, Soto, Alvarado,
Espinoza, Lara, Ávila, Ríos, Delgado, Cervantes, Navarro, Sandoval, Campos, Vega, Silva, Fuentes, Carrillo, Solís,
Mejía, Valdez, Rosas, León, Robles, Núñez, Márquez, Rosales, Ibarra, Acosta, Pacheco, Figueroa, Molina, Trejo,
Cabrera, Calderón, Zamora, Padilla, Escobar, Miranda, Salas, Rangel, Mora, Peña, Beltrán, Galindo, Camacho,
Ponce, Villegas, Zúñiga, Montes, Hidalgo, Benítez, Valencia, Orozco, Tapia, Arellano, Meza, Maldonado, Esquivel,
Barrera, Lozano, Pineda, Osorio, Cano, Ochoa, Leyva, Velasco, Serrano, Paredes, Duarte, Vera, Nava, Gallegos,
Arias, Montoya, Rubio, Marín, Bravo, Villanueva, Sosa, Cisneros, Valenzuela, Quintero, Parra, Cárdenas, Ayala,
Huerta, Avendaño, Andrade, Arroyo, Bernal, Bustamante, Carmona, Carrasco, Ceballos, Corona, Coronado, Cuevas,
Dávila, De la Cruz, De la Rosa, De León, Del Ángel, Echeverría, Enríquez, Escamilla, Esparza, Félix, Franco,
Galván, Gallardo, Gamboa, Garza, Gil, Godínez, Granados, Guerra, Hinojosa, Islas, Lima, Lugo, Macías, Magaña,
Manzano, Mata, Mercado, Montero, Montiel, Mota, Murillo, Nieto, Olvera, Olivares, Pantoja, Pichardo, Quiroz,
Rendón, Reyna, Rico, Rincón, Rivas, Saavedra, Salinas, Santana, Santos, Sierra, Tovar, Trujillo, Uribe, Urbina,
Valadez, Valle, Varela, Vergara, Villa, Villarreal, Zapata, Zavala, Yáñez, Aguirre, Alcántara, Almaraz, Amador,
Anaya, Arteaga, Ascencio, Barajas, Barrios, Becerra, Bello, Blanco, Bonilla, Briseño, Burgos, Caballero, Cadena,
Calvillo, Carbajal, Casas, Castañeda, Cázares, Cedillo, Cerón, Chacón, Colín, Córdova, Correa, Cota, Cuéllar,
Dorantes, Elizondo, Escalante, Espinosa, Estrella, Farías, Fernández, Frías, Gaona, Garibay, Gaytán, Girón,
Guillén, Guevara, Ibáñez, Iglesias, Jasso, Jurado, Ledesma, Limón, Llamas, Loera, Longoria, Lucero, Madrigal,
Maya, Medrano, Mondragón, Monroy, Montaño, Moya, Mújica, Navarrete, Negrete, Neri, Noriega, Ocampo, Olmos,
Oropeza, Padrón, Palacios, Palma, Paz, Pedraza, Plata, Quezada, Quintana, Rentería, Robledo, Rocha, Roldán,
Rosado, Ruelas, Sáenz, Salgado, Samaniego, Segura, Sepúlveda, Serna, Sotelo, Suárez, Tamayo, Tello, Terán,
Toledo, Treviño, Tirado, Ugalde, Ulloa, Vallejo, Vela, Venegas, Verdugo, Vidal, Villalobos, Villaseñor, Zaragoza,
Zepeda, Chan, Canché, Pech, Pool, May, Dzul, Cauich, Tun, Xool, Ek, Couoh, Balam, Can, Uc, Pat, Tzab, Herrera,
Abarca, Acevedo, Aceves, Albarrán, Alcalá, Alemán, Alfaro, Altamirano, Amaya, Angulo, Aparicio, Aranda, Arenas,
Argüello, Arriaga, Arreola, Avilés, Baeza, Ballesteros, Bañuelos, Barragán, Barrón, Bermúdez, Berumen, Borja,
Cabello, Cabral, Cáceres, Camarillo, Candelario, Cantú, Carranza, Castelán, Celis, Cid, Covarrubias, Cuenca,
Del Río, Díaz de León, Durán, Escobedo, Esquivias, Estévez, Ferrer, Gallo, Garnica, Gaspar, Grajales, Heredia,
Hurtado, Jaramillo, Lemus, Lerma, Leal, Licea, Lira, Loza, Luján, Mancilla, Manríquez, Mares, Mariscal, Medel,
Mendiola, Meraz, Millán, Moctezuma, Monreal, Montalvo, Muñiz, Nájera, Nolasco, Ojeda, Olguín, Orta, Ozuna,
Pardo, Peralta, Perea, Piña, Portillo, Prado, Puente, Quintanilla, Rayas, Regalado, Riojas, Rivero, Roque,
Ruvalcaba, Saldaña, Sauceda, Solano, Soria, Tafoya, Tejeda, Tinoco, Trinidad, Urías, Valerio, Vaca, Villalba,
Villeda, Zárate, Zermeño
""")


def pesos_por_rango(lista, s=0.7, desfase=6):
    """Peso tipo Zipf: los primeros de la lista son más frecuentes."""
    return [1 / (i + desfase) ** s for i in range(len(lista))]


# ------------------------------------------------------------------------------------------- empleo
PUESTOS = _unicos("""
Auxiliar administrativo, Operador de producción, Vendedor, Docente, Chofer, Contador, Técnico de mantenimiento,
Analista, Almacenista, Supervisor, Cajero, Recepcionista, Guardia de seguridad, Cocinero, Mesero, Ayudante general,
Soldador, Electricista, Mecánico automotriz, Montacarguista, Capturista de datos, Ejecutivo de ventas,
Agente de call center, Enfermero, Auxiliar de enfermería, Químico de laboratorio, Ingeniero de procesos,
Ingeniero de calidad, Inspector de calidad, Programador, Soporte técnico, Diseñador gráfico, Gerente de tienda,
Jefe de producción, Coordinador de logística, Repartidor, Operador de transporte, Carpintero, Albañil,
Plomero, Pintor, Jardinero, Intendente, Lavaplatos, Panadero, Carnicero, Costurera, Cortador, Empacador,
Estibador, Promotor, Asesor financiero, Auxiliar contable, Abogado, Asistente de dirección, Secretaria,
Archivista, Bibliotecario, Educadora, Profesor de educación física, Trabajador social, Psicólogo, Nutriólogo,
Farmacéutico, Dependiente de farmacia, Óptico, Fotógrafo, Operador de maquinaria, Tornero, Fresador,
Técnico electrónico, Técnico en refrigeración, Instalador de redes, Operador de grúa, Supervisor de obra,
Arquitecto, Ingeniero civil, Topógrafo, Agrónomo, Jornalero agrícola, Ordeñador, Avicultor, Pescador,
Operador de planta, Laboratorista industrial, Comprador, Gestor de cobranza, Analista de crédito,
Ejecutivo bancario, Cajero bancario, Auditor, Agente de seguros, Asesor inmobiliario, Hostess, Barista,
Recamarista, Camarista, Botones, Conductor de plataforma, Mensajero, Operador de montacargas, Despachador,
Gasolinero, Velador, Encargado de almacén, Jefe de turno, Gerente de recursos humanos, Reclutador, Capacitador
""")

# ------------------------------------------------------------------------------------------- expediente
ALERGIAS = _unicos("""
Penicilina, Sulfonamidas, AINEs, Ácido acetilsalicílico, Látex, Mariscos, Polen, Ácaros del polvo, Pelo de gato,
Cefalosporinas, Metamizol, Yodo (medio de contraste), Huevo, Leche de vaca, Cacahuate, Nueces, Fresa, Picadura de
abeja, Picadura de hormiga, Níquel, Tetraciclinas, Macrólidos, Quinolonas, Carbamazepina, Fenitoína, Codeína,
Morfina, Lidocaína, Gluten, Soya, Pescado, Moho, Esparadrapo, Clorhexidina, Paracetamol
""")

# nombre, prefijos CIE-10 del catálogo, edad mínima, edad típica de inicio (min, max), probabilidad por grupo de
# edad (<15, 15-39, 40-59, 60+), sexo (None = ambos)
PADECIMIENTOS = [
    ('Diabetes mellitus tipo 2', ('E11',), 25, (35, 65), (0, .03, .16, .27), None),
    ('Hipertensión arterial sistémica', ('I10', 'I11'), 25, (35, 65), (0, .05, .22, .42), None),
    ('Dislipidemia', ('E78',), 20, (30, 60), (0, .06, .18, .22), None),
    ('Obesidad', ('E66',), 6, (8, 45), (.08, .18, .24, .18), None),
    ('Asma', ('J45',), 3, (3, 30), (.06, .04, .03, .03), None),
    ('Enfermedad pulmonar obstructiva crónica', ('J44',), 45, (50, 75), (0, 0, .02, .07), None),
    ('Hipotiroidismo', ('E03',), 15, (20, 60), (0, .02, .05, .06), 'M'),
    ('Enfermedad renal crónica', ('N18',), 30, (45, 75), (0, .003, .02, .07), None),
    ('Artritis reumatoide', ('M05', 'M06'), 20, (30, 60), (0, .005, .015, .02), None),
    ('Osteoartrosis', ('M15', 'M16', 'M17'), 40, (45, 75), (0, 0, .07, .2), None),
    ('Cardiopatía isquémica', ('I20', 'I25'), 40, (45, 80), (0, 0, .02, .07), None),
    ('Insuficiencia cardíaca', ('I50',), 50, (55, 85), (0, 0, .005, .04), None),
    ('Epilepsia', ('G40',), 1, (2, 30), (.008, .008, .008, .008), None),
    ('Trastorno depresivo', ('F32', 'F33'), 15, (18, 60), (0, .04, .05, .05), None),
    ('Trastorno de ansiedad', ('F41',), 15, (18, 50), (0, .04, .04, .03), None),
    ('Hiperplasia prostática benigna', ('N40',), 50, (50, 80), (0, 0, .06, .25), 'H'),
    ('Insuficiencia venosa periférica', ('I83', 'I87'), 30, (35, 70), (0, .02, .07, .12), None),
    ('Enfermedad por reflujo gastroesofágico', ('K21',), 15, (20, 60), (0, .04, .07, .08), None),
    ('Migraña', ('G43',), 12, (14, 40), (0, .06, .04, .02), None),
    ('Hipertiroidismo', ('E05',), 18, (20, 50), (0, .005, .005, .004), None),
    ('Gota', ('M10',), 30, (35, 70), (0, .002, .015, .03), 'H'),
    ('Psoriasis', ('L40',), 10, (15, 50), (.002, .01, .012, .012), None),
    ('Fibrilación auricular', ('I48',), 50, (60, 85), (0, 0, .004, .03), None),
    ('Cirrosis hepática', ('K74',), 35, (45, 70), (0, 0, .006, .01), None),
]

TIPOS_SANGRE = (['O+', 'A+', 'B+', 'O-', 'A-', 'AB+', 'B-', 'AB-'], [59, 24, 9, 3, 2, 2, 0.6, 0.4])

# ------------------------------------------------------------------------------------------- textos de las notas
DURACION_EN_SINTOMA = re.compile(r' de \d+ (?:día|días|semana|semanas|mes|meses) de evolución$')
SINTOMAS_FRASES = [
    'Refiere {a} de {d} de evolución.',
    'Acude por {a}, de {d} de evolución.',
    'Paciente que refiere {a}; además {b}. Evolución de {d}.',
    'Inicia hace {d} con {a}, agregándose {b}.',
    '{A}. Niega otros síntomas.',
    'Cuadro de {d} caracterizado por {a} y {b}.',
    'Refiere {a}, acompañado de {b} y {c}.',
    'Motivo de consulta: {a}. Tiempo de evolución: {d}.',
    '{A}; refiere automedicación sin mejoría.',
    'Familiar refiere {a} de {d} de evolución.',
    'Presenta {a} desde hace {d}, que ha ido en aumento.',
    '{A}, que se exacerba por las noches. Evolución de {d}.',
]
DURACIONES = ['un día', 'dos días', 'tres días', 'cuatro días', 'cinco días', 'una semana', 'diez días',
              'dos semanas', 'tres semanas', 'un mes', 'dos meses', 'varios meses', '12 horas', '6 horas', '48 horas']
CONTROL_FRASES = [
    'Acude a cita de control. Asintomático.',
    'Acude a control; refiere apego al tratamiento.',
    'Acude a control mensual; sin datos de alarma.',
    'Paciente en control; refiere sentirse bien.',
    'Acude a control y surtimiento de receta.',
    'Acude a revisión de resultados de laboratorio.',
    'Control subsecuente; refiere apego parcial a la dieta.',
]
PRONOSTICOS = {
    'Leve': (['Bueno para la vida y la función', 'Bueno', 'Bueno a corto plazo', 'Favorable'], [40, 30, 15, 15]),
    'Moderada': (['Bueno para la vida, reservado para la función', 'Reservado a evolución', 'Bueno', 'Favorable con tratamiento'],
                 [35, 25, 25, 15]),
    'Grave': (['Reservado a evolución', 'Malo para la vida a corto plazo', 'Grave', 'Reservado para la vida y la función'],
              [45, 15, 15, 25]),
}
RECOMENDACIONES = {
    'general': ['Abundantes líquidos', 'Reposo relativo', 'Acudir a urgencias ante datos de alarma',
                'Continuar tratamiento indicado', 'Cita de control en un mes', 'Lavado frecuente de manos',
                'Evitar la automedicación', 'Cita abierta a urgencias', 'Control con su médico familiar en 15 días',
                'Tomar los medicamentos en horario', 'Vigilar la temperatura', 'Dieta blanda'],
    'cronico': ['Dieta baja en sal', 'Dieta baja en azúcares y grasas', 'Ejercicio aeróbico 30 minutos diarios',
                'Toma de glucosa capilar en casa', 'Registro de presión arterial en casa', 'Revisión diaria de los pies',
                'Acudir a grupo de autoayuda DiabetIMSS', 'Reducir el consumo de refrescos', 'Control de peso',
                'Evitar el tabaco y el alcohol', 'Solicitar estudios de control', 'Apego estricto al tratamiento'],
    'nino': ['Esquema de vacunación al corriente', 'Lactancia materna exclusiva', 'Ablactación a partir de los 6 meses',
             'Vigilar datos de deshidratación', 'Medidas físicas para la fiebre', 'Control de peso y talla en un mes',
             'Suero oral a libre demanda', 'Estimulación temprana', 'Higiene bucal'],
    'prenatal': ['Ácido fólico diario', 'Acudir a urgencias si hay sangrado o salida de líquido', 'Vigilar movimientos fetales',
                 'Dieta balanceada', 'Control prenatal mensual', 'Reportar dolor de cabeza intenso o visión borrosa',
                 'Evitar cargar objetos pesados'],
    'trauma': ['Reposo de la extremidad', 'Aplicar hielo local 20 minutos', 'Elevar la extremidad',
               'Uso de cabestrillo', 'Vigilar coloración y temperatura de los dedos', 'Rehabilitación al retirar la férula',
               'No apoyar la extremidad', 'Curación diaria de la herida'],
    'mental': ['Terapia psicológica', 'Higiene del sueño', 'Actividad física regular', 'Red de apoyo familiar',
               'Evitar el alcohol', 'Acudir a urgencias ante ideas de daño'],
}
INDICACIONES_EGRESO = ['Reposo relativo en casa', 'Acudir a su UMF en 7 días', 'Tomar los medicamentos indicados',
                       'Acudir a urgencias ante datos de alarma', 'Dieta blanda', 'Curación diaria de la herida',
                       'Retiro de puntos en 10 días', 'Cita a consulta externa de la especialidad', 'Dieta para diabético',
                       'Control de glucosa capilar', 'Rehabilitación física', 'Evitar esfuerzos por 4 semanas',
                       'Vigilar la temperatura', 'Uso de faja abdominal', 'Incapacidad por el tiempo indicado']
MOTIVOS_CAMBIO_CAMA = ['Aislamiento', 'Cercanía a enfermería', 'Mantenimiento de la cama', 'Cambio de sala',
                       'Requiere monitoreo', 'Solicitud del paciente', 'Reacomodo por ocupación']
METODOS_LABORATORIO = ['Fotometría automatizada', 'Citometría de flujo', 'Inmunoensayo', 'Microscopía',
                       'Quimioluminiscencia', 'Electroquímica (ISE)', 'Turbidimetría', 'Cromatografía líquida',
                       'Aglutinación', 'Cultivo e identificación automatizada', 'Tira reactiva y microscopía']

# ------------------------------------------------------------------------------------------- reglas clínicas
# Categoría del diagnóstico (inicio del nombre en diagnostico.xlsx) -> sistemas de sintoma.xlsx que la explican.
SISTEMAS_POR_CATEGORIA = {
    'Enfermedades infecciosas': ['General y Constitucional', 'Gastrointestinal', 'Respiratorio', 'Dermatológico'],
    'Neoplasias': ['General y Constitucional', 'Hematológico', 'Gastrointestinal'],
    'Enfermedades endocrinas': ['Endocrino y Metabólico', 'General y Constitucional'],
    'Enfermedades del sistema nervioso': ['Neurológico'],
    'Enfermedades del ojo': ['Oftalmológico'],
    'Enfermedades del sistema circulatorio': ['Cardiovascular'],
    'Enfermedades del sistema respiratorio': ['Respiratorio', 'Otorrinolaringológico'],
    'Enfermedades de la piel': ['Dermatológico'],
    'Enfermedades del sistema genitourinario': ['Genitourinario', 'Gineco-Obstétrico'],
    'Factores que influyen': ['General y Constitucional'],
    'Enfermedades del sistema digestivo': ['Gastrointestinal'],
    'Enfermedades del sistema osteomuscular': ['Musculoesquelético'],
    'Traumatismos': ['Musculoesquelético', 'Neurológico', 'Dermatológico'],
    'Trastornos mentales': ['Psiquiátrico'],
    'Enfermedades del oído': ['Otorrinolaringológico'],
    'Síntomas y signos': ['General y Constitucional', 'Gastrointestinal', 'Neurológico', 'Cardiovascular'],
    'Embarazo': ['Gineco-Obstétrico'],
    'Enfermedades de la sangre': ['Hematológico', 'General y Constitucional'],
    'Afecciones perinatales': ['General y Constitucional', 'Respiratorio', 'Gastrointestinal'],
}
# Peso de cada categoría según el tipo de atención y la edad (niño < 15, adulto < 60, adulto mayor).
PESOS_CATEGORIA = {
    'consulta': {
        'nino': {'Enfermedades del sistema respiratorio': 30, 'Enfermedades infecciosas': 15, 'Factores que influyen': 15,
                 'Enfermedades del sistema digestivo': 9, 'Enfermedades de la piel': 8, 'Enfermedades del oído': 6,
                 'Traumatismos': 5, 'Afecciones perinatales': 4, 'Enfermedades de la sangre': 2, 'Enfermedades del ojo': 2,
                 'Síntomas y signos': 3, 'Trastornos mentales': 1, 'Enfermedades del sistema nervioso': 1,
                 'Enfermedades endocrinas': 1, 'Enfermedades del sistema genitourinario': 2},
        'adulto': {'Enfermedades del sistema respiratorio': 15, 'Enfermedades del sistema digestivo': 10,
                   'Enfermedades del sistema osteomuscular': 12, 'Enfermedades del sistema genitourinario': 8,
                   'Enfermedades endocrinas': 8, 'Enfermedades del sistema circulatorio': 6, 'Factores que influyen': 9,
                   'Trastornos mentales': 5, 'Enfermedades de la piel': 5, 'Traumatismos': 6, 'Enfermedades infecciosas': 6,
                   'Enfermedades del sistema nervioso': 4, 'Enfermedades del ojo': 3, 'Enfermedades del oído': 2,
                   'Síntomas y signos': 4, 'Embarazo': 6, 'Enfermedades de la sangre': 1, 'Neoplasias': 1},
        'mayor': {'Enfermedades del sistema circulatorio': 18, 'Enfermedades endocrinas': 14,
                  'Enfermedades del sistema osteomuscular': 12, 'Enfermedades del sistema respiratorio': 10,
                  'Enfermedades del sistema digestivo': 8, 'Enfermedades del sistema genitourinario': 7,
                  'Enfermedades del ojo': 6, 'Enfermedades del sistema nervioso': 5, 'Neoplasias': 4,
                  'Trastornos mentales': 3, 'Factores que influyen': 5, 'Síntomas y signos': 4, 'Traumatismos': 3,
                  'Enfermedades de la piel': 3, 'Enfermedades de la sangre': 2, 'Enfermedades infecciosas': 3,
                  'Enfermedades del oído': 2},
    },
    'urgencia': {
        'nino': {'Enfermedades del sistema respiratorio': 25, 'Traumatismos': 22, 'Enfermedades infecciosas': 18,
                 'Enfermedades del sistema digestivo': 12, 'Síntomas y signos': 10, 'Afecciones perinatales': 3,
                 'Enfermedades del sistema nervioso': 4, 'Enfermedades de la piel': 3, 'Enfermedades del oído': 3},
        'adulto': {'Traumatismos': 25, 'Enfermedades del sistema digestivo': 15, 'Enfermedades del sistema respiratorio': 10,
                   'Enfermedades del sistema circulatorio': 8, 'Síntomas y signos': 10, 'Enfermedades infecciosas': 7,
                   'Embarazo': 9, 'Enfermedades del sistema genitourinario': 7, 'Enfermedades del sistema nervioso': 4,
                   'Trastornos mentales': 2, 'Enfermedades endocrinas': 3},
        'mayor': {'Enfermedades del sistema circulatorio': 22, 'Enfermedades del sistema respiratorio': 16,
                  'Traumatismos': 12, 'Enfermedades endocrinas': 10, 'Enfermedades del sistema digestivo': 12,
                  'Síntomas y signos': 10, 'Enfermedades del sistema genitourinario': 7, 'Enfermedades del sistema nervioso': 7,
                  'Neoplasias': 4},
    },
}
# Medicamentos (id de 09_medicamento.xlsx) para cada categoría de diagnóstico.
MEDICAMENTOS_POR_CATEGORIA = {
    'Enfermedades infecciosas': [21, 22, 23, 24, 29, 31, 36, 42, 43, 47, 52, 56, 57, 58, 63, 64, 65, 1, 2, 129, 125],
    'Neoplasias': [1, 17, 108, 120, 115, 162, 164, 185],
    'Enfermedades endocrinas': [95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 106, 107, 82, 84, 85],
    'Enfermedades del sistema nervioso': [1, 5, 146, 147, 148, 150, 151, 152, 155, 161],
    'Enfermedades del ojo': [178, 179, 180],
    'Enfermedades del sistema circulatorio': [66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 78, 82, 86, 87, 14, 93, 94],
    'Enfermedades del sistema respiratorio': [1, 2, 4, 21, 22, 23, 36, 131, 133, 135, 136, 137, 138, 139, 140, 141,
                                              142, 143, 144],
    'Enfermedades de la piel': [61, 62, 48, 181, 182, 183, 142, 144, 45, 29],
    'Enfermedades del sistema genitourinario': [42, 44, 39, 31, 184, 1, 123, 58, 47],
    'Factores que influyen': [162, 163, 164, 165, 166, 1],
    'Enfermedades del sistema digestivo': [115, 117, 118, 119, 120, 123, 125, 126, 127, 128, 129, 130, 47],
    'Enfermedades del sistema osteomuscular': [1, 4, 5, 6, 7, 9, 11, 16, 17, 113, 114, 108, 166, 185],
    'Traumatismos': [1, 4, 6, 7, 9, 11, 17, 174, 182, 183],
    'Trastornos mentales': [153, 154, 155, 156, 159, 160],
    'Enfermedades del oído': [186, 187, 21, 1],
    'Síntomas y signos': [1, 4, 11, 123, 142],
    'Embarazo': [162, 163, 164, 166, 1, 165],
    'Enfermedades de la sangre': [164, 162, 165, 168],
    'Afecciones perinatales': [2, 22, 143, 129, 60, 164],
}
# Tratamiento específico por clave CIE-10 (se usa antes que el de la categoría).
MEDICAMENTOS_POR_CLAVE = {
    'E11': [95, 96, 97, 98, 99, 100, 101, 102, 104], 'E10': [102, 103, 104, 105], 'I10': [66, 67, 68, 69, 70, 71, 72, 74, 75],
    'I11': [66, 68, 76, 78, 72], 'E78': [82, 83, 84, 85], 'E03': [106], 'E05': [107, 73], 'J45': [131, 136, 137, 138],
    'J44': [133, 134, 137, 131], 'N18': [76, 164, 166, 167, 168, 68], 'M05': [185, 108, 162, 7], 'M06': [185, 108, 162, 7],
    'M15': [1, 16, 7, 5], 'M16': [1, 16, 7, 5], 'M17': [1, 16, 7, 5], 'I20': [14, 86, 82, 87, 88, 72],
    'I25': [14, 86, 82, 72, 87], 'I50': [76, 78, 89, 68, 72], 'G40': [146, 147, 148, 150], 'F32': [153, 154, 155],
    'F33': [153, 154, 155], 'F41': [154, 153, 156], 'N40': [184], 'K21': [115, 117, 119, 120], 'K29': [115, 117, 118, 119],
    'G43': [1, 5, 4, 73], 'M10': [113, 114, 4], 'L40': [183, 185], 'I48': [72, 89, 90, 93, 94], 'K74': [78, 76, 128, 73],
    'J00': [1, 2, 141, 142, 144], 'J01': [23, 21, 1, 142], 'J02': [21, 22, 23, 27, 36, 1], 'J03': [21, 22, 23, 27, 36, 1],
    'J06': [1, 2, 141, 142, 144, 139], 'J20': [139, 140, 141, 1, 23], 'J18': [23, 36, 41, 1], 'J30': [142, 143, 144, 138],
    'N30': [44, 42, 39, 31], 'N39': [44, 42, 39, 31], 'N10': [39, 41, 31], 'A09': [129, 47, 125], 'A01': [39, 42],
    'B82': [63, 64, 47], 'K59': [126, 127, 128], 'M54': [7, 5, 9, 4, 1, 17], 'R51': [1, 4], 'H10': [178, 179],
    'H66': [21, 22, 23, 1, 186], 'H60': [186, 187], 'L01': [29, 30, 61], 'L20': [183, 142, 144], 'B35': [61, 62, 58],
    'B37': [58, 60, 62], 'O23': [44, 31, 162], 'Z34': [162, 163, 164], 'Z35': [162, 164, 14], 'O24': [102, 103, 162],
    'D50': [164, 162, 165], 'H40': [180], 'E66': [], 'H04': [179], 'K80': [123, 1, 11], 'K35': [9, 34], 'S': [1, 4, 6, 9, 11, 17],
    'T': [1, 4, 182, 183], 'Z00': [],
}
# Estudios específicos por clave CIE-10 (antes que los de la categoría).
ESTUDIOS_POR_CLAVE = {
    'E11': [8, 11, 13, 16, 28, 9, 27], 'E10': [8, 11, 28, 15], 'I10': [10, 13, 15, 27, 54, 71], 'I11': [54, 68, 10],
    'E78': [13, 14], 'N18': [16, 15, 28, 29, 1, 59], 'E03': [22, 61], 'E05': [22, 61], 'J45': [45, 55, 1],
    'J44': [45, 55, 21], 'K21': [74], 'K29': [74, 1], 'N40': [37, 59, 27], 'I20': [20, 54, 68, 69, 13],
    'I25': [54, 68, 69, 70, 13], 'I48': [54, 70, 68, 5], 'I50': [54, 68, 45, 10], 'M17': [47], 'M16': [47],
    'M05': [36, 2, 1], 'M06': [36, 2, 1], 'G40': [72, 65], 'Z34': [39, 49, 27, 1], 'Z35': [39, 49, 27, 1, 8],
    'Z00': [], 'C50': [51, 60, 1], 'C61': [37, 59], 'C53': [44, 50], 'N30': [27, 40], 'N39': [27, 40], 'N10': [27, 40, 1],
    'A09': [30, 31, 42], 'J18': [45, 1], 'J02': [41], 'J03': [41], 'D50': [1, 18], 'K80': [48, 14], 'K35': [1, 48],
    'S': [47, 56, 57, 63, 65], 'M54': [57, 56], 'O': [49, 1, 27, 38], 'Z12.3': [51], 'Z12.4': [44], 'Z12.5': [37],
}


def por_clave(tabla, clave):
    """Lo de la tabla para el prefijo CIE-10 más largo que coincida con la clave (None si no hay)."""
    for n in (5, 3, 1):
        if clave[:n] in tabla:
            return tabla[clave[:n]]
    return None


# Alergia del expediente -> nombres de medicamento que no se le recetan a quien la tiene (expresión sobre el nombre en
# minúsculas). sql/13_revision.sql revisa lo mismo sobre la base: si cambia aquí, cambia allá.
_AINES = 'ibuprofeno|naproxeno|diclofenaco|ketorolaco|indometacina'
ALERGIA_FARMACOS = {
    'Penicilina': 'amoxicilina|ampicilina|penicilina|dicloxacilina',
    'Cefalosporinas': '^cef',
    'Sulfonamidas': 'sulfametoxazol|sulfadiazina',
    'AINEs': _AINES + '|celecoxib|metamizol|acetilsalicílico',
    'Ácido acetilsalicílico': _AINES + '|acetilsalicílico',
    'Metamizol': 'metamizol',
    'Paracetamol': 'paracetamol',
    'Macrólidos': 'azitromicina|claritromicina|eritromicina',
    'Quinolonas': 'floxacino',
    'Tetraciclinas': 'doxiciclina|tetraciclina',
    'Morfina': '^morfina',
    'Carbamazepina': 'carbamazepina',
    'Fenitoína': 'fenitoína',
    'Lidocaína': 'lidocaína',
}
# Antiinflamatorios que no se combinan entre sí en una misma receta
AINES_NO_COMBINABLES = _AINES + '|celecoxib'

URGENCIAS_MEDICAMENTOS = [8, 10, 12, 18, 20, 34, 77, 110, 116, 121, 122, 124, 132, 134, 145, 157, 169, 170, 171]
# Estudios (id de 17_estudio.xlsx) que se piden para cada categoría.
ESTUDIOS_POR_CATEGORIA = {
    'Enfermedades infecciosas': [1, 2, 27, 30, 31, 32, 40, 41, 42, 43, 45],
    'Neoplasias': [1, 10, 14, 19, 48, 52, 66],
    'Enfermedades endocrinas': [8, 9, 10, 11, 12, 13, 22, 26, 28, 61],
    'Enfermedades del sistema nervioso': [1, 10, 15, 65, 72, 73],
    'Enfermedades del ojo': [8, 11],
    'Enfermedades del sistema circulatorio': [1, 10, 13, 15, 20, 54, 68, 69, 70, 71, 62],
    'Enfermedades del sistema respiratorio': [1, 21, 41, 43, 45, 55, 58, 66],
    'Enfermedades de la piel': [1, 36, 63],
    'Enfermedades del sistema genitourinario': [16, 27, 28, 29, 37, 40, 44, 50, 59],
    'Factores que influyen': [1, 9, 13, 27, 44, 51, 37, 38, 39, 49],
    'Enfermedades del sistema digestivo': [1, 14, 17, 30, 31, 42, 46, 48, 74],
    'Enfermedades del sistema osteomuscular': [2, 36, 47, 56, 57, 63, 64, 67],
    'Traumatismos': [1, 5, 47, 52, 56, 57, 63, 65],
    'Trastornos mentales': [1, 10, 22],
    'Enfermedades del oído': [1, 58],
    'Síntomas y signos': [1, 9, 15, 27, 45, 48, 54],
    'Embarazo': [1, 4, 23, 27, 38, 39, 49],
    'Enfermedades de la sangre': [1, 3, 5, 18],
    'Afecciones perinatales': [1, 4, 8, 15],
}


# Estudios que solo aplican a un sexo o a partir de cierta edad: id -> (sexo, edad mínima, edad máxima)
ESTUDIO_SEXO_EDAD = {37: ('H', 40, 120), 44: ('M', 21, 120), 51: ('M', 40, 120), 60: ('M', 15, 120),
                     50: ('M', 12, 120), 23: ('M', 12, 55), 38: ('M', 12, 55), 39: ('M', 15, 45), 49: ('M', 15, 45),
                     64: (None, 45, 120), 24: (None, 12, 120), 12: (None, 12, 120), 69: (None, 18, 120),
                     55: (None, 6, 120), 26: (None, 12, 120)}

# Especialidad (área médica) que atiende cada categoría en consulta externa y en hospitalización.
AREA_ESPECIALIDAD = {
    'Enfermedades del sistema circulatorio': (18, 12), 'Enfermedades del sistema respiratorio': (26, 12),
    'Enfermedades del sistema genitourinario': (25, 16, 12), 'Embarazo': (16,), 'Factores que influyen': (16, 12),
    'Enfermedades de la piel': (32,), 'Enfermedades del ojo': (33,), 'Enfermedades del sistema osteomuscular': (17, 12),
    'Traumatismos': (17,), 'Afecciones perinatales': (14,), 'Enfermedades endocrinas': (12,),
}
AREA_HOSPITAL = {
    'Traumatismos': (17, 13), 'Enfermedades del sistema osteomuscular': (17,), 'Embarazo': (16,),
    'Enfermedades del sistema circulatorio': (18, 12), 'Enfermedades del sistema digestivo': (13, 12),
    'Neoplasias': (13, 12), 'Afecciones perinatales': (14,),
}


def categoria_corta(categoria):
    """La clave de las tablas de arriba que corresponde a una categoría del catálogo."""
    return next((k for k in SISTEMAS_POR_CATEGORIA if categoria.startswith(k)), None)


# Reglas por sexo y edad (edad en años cumplidos al momento de la atención).
_SOLO_MUJER = re.compile(r'^(C5[0-8]|D0[6-7]|D2[4-8]|E28|F53|G43\.8|M81\.0|N6[01]|N[7-9]\d|O\d|Z01\.4|Z12\.[34]|Z3[0-9])')
_SOLO_HOMBRE = re.compile(r'^(C6[0-3]|N4[0-9]|N5[01]|Q5[3-5]|Z12\.5)')
_TEXTO_MUJER = re.compile(r'(?i)ces[aá]rea|histerectom|salpingoclasia|ovari|[uú]ter|vagin|vulv|menstru|embaraz|mama')
_TEXTO_HOMBRE = re.compile(r'(?i)pr[oó]stat|test[ií]c|escrot|glande|prepucio')


# Diagnósticos propios de cierta edad: clave CIE-10 (completa o sus 3 primeros caracteres) -> (mínima, máxima)
_ADOLESCENTE, _JOVEN, _ADULTO = (12, 120), (15, 120), (18, 120)
EDAD_POR_CLAVE = {
    # transmisión sexual (la sífilis congénita, A50, queda fuera)
    'A51': _JOVEN, 'A53': _JOVEN, 'A54': _JOVEN, 'A56': _JOVEN, 'A59': _JOVEN, 'A60': _JOVEN, 'A63': _JOVEN,
    'B02.2': _ADULTO, 'D25': _ADULTO, 'D68.6': _JOVEN, 'E66': (6, 120), 'E88.8': _ADOLESCENTE,
    'F10': _JOVEN, 'F15': _JOVEN, 'F25': _JOVEN, 'F31': _JOVEN, 'F32': _ADOLESCENTE, 'F33': _ADOLESCENTE,
    'F45': _ADOLESCENTE, 'F50': _ADOLESCENTE,
    'G12.2': (25, 120), 'G35': _JOVEN, 'G44.0': _ADULTO, 'G45': (30, 120), 'G56': _ADULTO, 'G57.1': _ADULTO,
    'G63.2': (25, 120), 'G81.9': (30, 120),
    'H34': (30, 120), 'H35.0': (25, 120), 'H35.3': (55, 120), 'H35.8': (25, 120), 'H36': (25, 120), 'H81.0': _ADULTO,
    'H91.1': (55, 120), 'H91.9': _ADULTO,
    'J42': (30, 120), 'J43': (40, 120), 'J84.1': (45, 120),
    'K00.6': (17, 120), 'K05.3': _ADULTO, 'K25': _ADOLESCENTE, 'K26': _ADOLESCENTE, 'K57': (30, 120),
    'K70': (30, 120), 'K80': _JOVEN, 'K81': _JOVEN, 'K83': _JOVEN, 'K85': _JOVEN, 'K86.1': _ADULTO,
    'N30.1': _ADULTO, 'N39.3': _ADULTO, 'N41': _ADULTO, 'N64.4': (12, 50), 'N70': _JOVEN, 'N71': _JOVEN,
    'N72': _JOVEN, 'N73': _JOVEN, 'N76': _ADOLESCENTE, 'N80': (15, 50), 'N83': (12, 50), 'N95': (45, 65),
    'N97': (18, 45),
    'R56.0': (0, 6), 'R73.0': _ADOLESCENTE,
    'Z02.1': _ADULTO, 'Z13.1': _ADULTO, 'Z13.6': _ADULTO, 'Z27.8': (0, 9), 'Z95.1': (30, 120),
}
# Lo mismo cuando la clave es genérica (p. ej. Z98.8) y la edad la dice la descripción
EDAD_POR_TEXTO = [
    (r'artroplastia|prótesis articular', (40, 120)),
    (r'histerectom|mastectom', (25, 120)),
    (r'hemorroidectom|túnel carpiano|safenectom|\badulto\b', _ADULTO),
    (r'colecistectom|septoplast', _JOVEN),
]


def _rango_edad(clave, texto):
    """(edad mínima, edad máxima) en que el diagnóstico es plausible."""
    t = texto.lower()
    for patron, rango in EDAD_POR_TEXTO:
        if re.search(patron, t):
            return rango
    propio = por_clave(EDAD_POR_CLAVE, clave)
    if propio:
        return propio
    if clave.startswith('P'):
        return 0, 0
    if clave.startswith(('J21', 'L22')) or 'lactante' in t:
        return 0, 2
    if clave.startswith('Z00.1'):
        return 0, 9
    if clave.startswith('Z00.2'):
        return 10, 19
    if clave.startswith('Q53'):
        return 0, 11
    if clave.startswith(('O', 'Z32', 'Z34', 'Z35', 'Z39', 'F53', 'N61', 'Z30')) or 'cesárea' in t or 'salpingoclasia' in t:
        return 15, 45
    if clave.startswith(('N91', 'N92', 'N94', 'G43.8', 'E28')):
        return 12, 50
    if clave.startswith(('F01', 'F03', 'G30')):
        return 60, 120
    if clave.startswith(('G20', 'N40', 'Z12.5', 'C61', 'M81')) or 'próstata' in t:
        return 45, 120
    if clave.startswith(('H25', 'H02.1')) or 'catarata' in t:
        return 50, 120
    if clave.startswith(('H52.4', 'Z12.3')):
        return 40, 120
    if clave.startswith(('Z01.4', 'Z12.4', 'N87', 'D06')):
        return 21, 120
    if clave.startswith(('C91.0', 'C92.0', 'C71', 'C81', 'C62', 'E10', 'G40.0', 'E03.1')):
        return 1, 120
    if clave.startswith('C'):
        return 30, 120
    if clave.startswith(('E11', 'I10', 'I11', 'I20', 'I21', 'I25', 'I48', 'I50', 'I63', 'I64', 'J44', 'N18', 'M15',
                         'M16', 'M17', 'E78', 'K74', 'I83', 'I87', 'M10')):
        return 25, 120
    return 0, 120


def regla_diagnostico(clave, texto):
    """Sexo ('H', 'M' o None) y rango de edad en que se admite el diagnóstico."""
    if _SOLO_MUJER.match(clave) or _TEXTO_MUJER.search(texto):
        sexo = 'M'
    elif _SOLO_HOMBRE.match(clave) or _TEXTO_HOMBRE.search(texto):
        sexo = 'H'
    else:
        sexo = None
    return sexo, _rango_edad(clave, texto)


def regla_sintoma(descripcion, sistema):
    """Sexo y rango de edad en que se admite el síntoma."""
    t = descripcion.lower()
    sexo, lo, hi = None, 0, 120
    if sistema == 'Gineco-Obstétrico' or re.search(r'menstru|vagin|vulv|mama|pez[oó]n|embaraz|lactancia', t):
        sexo, lo, hi = 'M', 12, 120
        if re.search(r'embaraz|trimestre|semana 37|lactancia|término', t):
            lo, hi = 15, 45
        elif 'postmenop' in t:
            lo = 45
        elif re.search(r'menstru|retraso', t):
            hi = 52
    elif re.search(r'test[ií]c|escrot|glande|prepucio', t):
        sexo = 'H'
    if 'lactante' in t:
        lo, hi = 0, 2
    elif 'niño sano' in t:
        lo, hi = 0, 9
    elif re.search(r'escolar en niño|\bniño\b', t):
        lo, hi = 3, 14
    return sexo, (lo, hi)
