"
I need a resource that is never available. The tests of the classes after me must run all the same. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedAbsentResourceTest suite run
```
"
Class {
	#name : 'PlantedAbsentResourceTest',
	#superclass : 'TestCase',
	#category : 'Planted-AbsentResource',
	#package : 'Planted-AbsentResource'
}

{ #category : 'accessing' }
PlantedAbsentResourceTest class >> resources [

	^ { PlantedServer }
]

{ #category : 'tests' }
PlantedAbsentResourceTest >> testServer [

	self assert: PlantedServer current isNotNil
]
