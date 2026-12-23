"
I need a resource whose set up the planted change breaks. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedResourceSetUpTest suite run
```
"
Class {
	#name : 'PlantedResourceSetUpTest',
	#superclass : 'TestCase',
	#category : 'Planted-ResourceSetUp',
	#package : 'Planted-ResourceSetUp'
}

{ #category : 'accessing' }
PlantedResourceSetUpTest class >> resources [

	^ { PlantedOpenAccount }
]

{ #category : 'tests' }
PlantedResourceSetUpTest >> testNumber [

	self assert: PlantedOpenAccount current total isInteger
]

{ #category : 'tests' }
PlantedResourceSetUpTest >> testTotal [

	self assert: PlantedOpenAccount current total equals: 3
]
