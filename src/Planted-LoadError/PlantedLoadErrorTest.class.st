"
My package does not load with the planted change: see `PlantedPreparedClass`. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedLoadErrorTest suite run
```
"
Class {
	#name : 'PlantedLoadErrorTest',
	#superclass : 'TestCase',
	#category : 'Planted-LoadError',
	#package : 'Planted-LoadError'
}

{ #category : 'tests' }
PlantedLoadErrorTest >> testState [

	self assert: PlantedPreparedClass state equals: 'ready'
]
