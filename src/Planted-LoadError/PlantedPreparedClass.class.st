"
I am initialized with a method that the planted change removes, so I do not load after it.

```smalltalk
PlantedPreparedClass state
```
"
Class {
	#name : 'PlantedPreparedClass',
	#superclass : 'Object',
	#classVars : [
		'State'
	],
	#category : 'Planted-LoadError',
	#package : 'Planted-LoadError'
}

{ #category : 'class initialization' }
PlantedPreparedClass class >> initialize [

	State := PlantedSetup prepare
]

{ #category : 'accessing' }
PlantedPreparedClass class >> state [

	^ State
]
