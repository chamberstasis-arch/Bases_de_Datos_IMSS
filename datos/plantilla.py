"""Plantilla de valores para los datos FICTICIOS: nombres, apellidos, puestos, padecimientos y textos clínicos.

Las listas son amplias para que, con un millón de personas, los valores no se repitan a cada rato, y van ordenadas
de más a menos frecuentes (el generador da más peso a las primeras, como ocurre en la población real).
Las reglas por sexo y edad evitan combinaciones imposibles: embarazo en hombres, próstata en mujeres, demencia
senil en niños, control del niño sano en adultos, etc.
"""
import re

from reglas import leer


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
# Los puestos de trabajo están en datos/reglas/puestos.csv (por modalidad y por división económica del patrón).

# ------------------------------------------------------------------------------------------- expediente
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
# Categoría del diagnóstico (inicio del nombre en diagnostico.csv) -> sistemas de sintoma.csv que la explican.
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
# Medicamentos, estudios y especialidad de cada diagnóstico (por clave CIE-10 o, si no la hay, por categoría):
# datos/reglas/medicamentos_diagnostico.csv, medicamentos_urgencias.csv, estudios_diagnostico.csv y
# especialidad_diagnostico.csv, por nombre; el generador los traduce a IDs.


def por_clave(tabla, clave):
    """Lo de la tabla para el prefijo CIE-10 más largo que coincida con la clave (None si no hay)."""
    for n in (5, 3, 1):
        if clave[:n] in tabla:
            return tabla[clave[:n]]
    return None


def categoria_corta(categoria):
    """La clave de las tablas de arriba que corresponde a una categoría del catálogo."""
    return next((k for k in SISTEMAS_POR_CATEGORIA if categoria.startswith(k)), None)


# Reglas por sexo y edad (edad en años cumplidos al momento de la atención).
# Diagnósticos de un solo sexo (datos/reglas/diagnosticos_sexo.csv): por el inicio de la clave o por el texto.
_SEXO = [(x['sexo'], re.compile(f"^({x['clave']})") if x['clave'] else None,
          re.compile(f"(?i){x['texto']}") if x['texto'] else None) for x in leer('diagnosticos_sexo')]


# Diagnósticos propios de cierta edad (datos/reglas/diagnosticos_edad.csv): mandan las reglas por texto, útiles
# cuando la clave es genérica (p. ej. Z98.8), y después la clave completa o sus 3 primeros caracteres.
_EDADES = leer('diagnosticos_edad')
EDAD_POR_TEXTO = [(x['texto'], (x['edad_min'], x['edad_max'])) for x in _EDADES if x['texto']]
EDAD_POR_CLAVE = {x['clave']: (x['edad_min'], x['edad_max']) for x in _EDADES if x['clave']}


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
    sexo = next((sx for sx, c, t in _SEXO if (c and c.match(clave)) or (t and t.search(texto))), None)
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
